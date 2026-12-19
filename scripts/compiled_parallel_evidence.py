"""Validate actual compiled parallel kernel timings and exact complete outputs."""
import hashlib
import math
from pathlib import Path
import re
import statistics
from graph_runtime_evidence import require, sha
from historical_parallel import matches
from measure_compiled_parallel import EXTENTS, WORKERS, ROUNDS, TRIALS, FLAGS, SOURCES, source, expected


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def compiled_parallel_table(rows):
    require(rows and rows[0].get('kind')=='header','missing compiled parallel header')
    h=rows[0]
    require(h['schema']==1 and h['utc'] and h['flags']==FLAGS and
            h['extents']==list(EXTENTS) and h['rounds']==ROUNDS and h['trials']==TRIALS,
            'wrong compiled parallel protocol')
    require(re.fullmatch(r'[0-9a-f]{40}',h['revision']) and sha(h['compiler_sha256'])
            and '18.1.8' in h['compiler_version']
            and matches(h, 'timing', SOURCES),
            'wrong compiled parallel provenance')
    host=h['host'];cpus=host['affinity']
    require(2<=len(cpus)<=8 and cpus==sorted(set(cpus)) and cpus==host['available_cpus'][:8]
            and host['cpu'] and host['system']=='Linux' and host['architecture']=='x86_64'
            and host['flags'] and host['ram'],'invalid compiled parallel host')
    workers=[w for w in WORKERS if w<=len(cpus)]
    require(h['workers']==workers and len(rows)==1+len(EXTENTS)*(1+ROUNDS*len(workers)),
            'missing or extra compiled parallel records')
    groups,binaries,index={},{},1
    for n in EXTENTS:
        checksum,output=expected(n)
        case=rows[index];index+=1
        require(case['kind']=='case' and case['n']==n
                and case['source_sha256']==digest(source(n).encode())
                and case['expected_checksum']==checksum and case['expected_output_sha256']==digest(output),
                'wrong compiled parallel case input or oracle')
        for rnd in range(ROUNDS):
            rotate=rnd%len(workers)
            for pos,w in enumerate(workers[rotate:]+workers[:rotate]):
                r=rows[index];index+=1
                require(r['kind']=='sample' and r['n']==n and r['workers']==w and
                        r['round']==rnd and r['position']==pos,'wrong compiled parallel sample order')
                require(sha(r['binary_sha256']) and sha(r['ir_sha256']) and
                        r['output_sha256']==digest(output),'wrong compiled parallel output or executable')
                key=(n,w)
                binaries.setdefault(key,(r['binary_sha256'],r['ir_sha256']))
                require(binaries[key]==(r['binary_sha256'],r['ir_sha256']),'changed compiled parallel executable')
                raw=r['raw_timing_lines'].encode()
                require(r['raw_stdout_sha256']==digest(raw+output),'changed compiled parallel raw output')
                lines=raw.splitlines()
                require(len(lines)==(TRIALS+1)*3,'wrong compiled parallel raw timer count')
                times=[]
                for t in range(TRIALS+1):
                    dur,bad,total=lines[3*t:3*t+3]
                    require(int(bad)==0 and float(total)==checksum,'wrong compiled parallel verification')
                    times.append(float(dur))
                require(type(r['wall_ns']) is int and all(math.isfinite(t) and t>0 for t in times)
                        and sum(times)<=r['wall_ns']/1e9 and
                        times[0]==r['first_seconds'] and times[1:]==r['steady_seconds'],
                        'invalid compiled parallel timing')
                groups.setdefault(key,[]).append(r)
    table=['|Extent|Workers|First dispatch μs|Reused μs (min–max)|Reused / serial|',
           '|---:|---:|---:|---:|---:|']
    for n in EXTENTS:
        def steady(w):return[t*1e6 for row in groups[n,w] for t in row['steady_seconds']]
        baseline=statistics.median(steady(1))
        for w in workers:
            ts=steady(w);med=statistics.median(ts)
            first=statistics.median(r['first_seconds']*1e6 for r in groups[n,w])
            table.append(f'|{n:,}|{w}|{first:.3f}|{med:.3f} ({min(ts):.3f}–{max(ts):.3f})|{med/baseline:.3f}×|')
    return h,table
