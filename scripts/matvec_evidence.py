"""Validate rectangular matvec output identities and timings, without reruns."""
from pathlib import Path
import re
import math
import shlex
import statistics

from boundary_bench import ACCEPTED, THREADS, digest, parse_output
from boundary_evidence import observation, sha
from matvec_bench import CASES, MODES, SOURCES, ROUNDS, CAPTURE, expected, order, source


def require(condition, detail):
    if not condition:
        raise ValueError('rectangular matvec: '+detail)


def validate(data, root=Path('.')):
    require(data.get('schema')==2 and data.get('accepted')==ACCEPTED and
            re.fullmatch('[0-9a-f]{40}',data.get('revision','')) and
            isinstance(data.get('utc'),str) and data['utc'].endswith('+00:00') and
            sha(data.get('compiler_sha256')) and sha(data.get('reference_sha256')),'provenance')
    sources=data.get('sources',{})
    require(set(sources)==set(SOURCES) and all(sha(v) for v in sources.values()),'source inventory')
    # Workload implementations must match. Compiler fingerprints are retained
    # as historical measurement provenance rather than tied to evolving HEAD.
    require(all(sources[p]==digest((root/p).read_bytes()) for p in SOURCES[:4]),'workload hashes')
    host=data.get('host',{})
    require(type(host.get('core')) is int and host['core']>=0 and host.get('threads')==THREADS and
            all(isinstance(host.get(k),str) and host[k] for k in ('cpu','os','clang','python','numpy')) and
            isinstance(host.get('simd'),list),'host')
    require(type(host.get('logical_cpus')) is int and host['logical_cpus']>0 and
            isinstance(host.get('allowed_cpus'),list) and host['allowed_cpus']==sorted(set(host['allowed_cpus'])) and
            all(type(c) is int and c>=0 for c in host['allowed_cpus']) and
            len(host['allowed_cpus'])<=host['logical_cpus'] and host['core'] in host['allowed_cpus'] and
            type(host.get('visible_mem_kib')) is int and host['visible_mem_kib']>0 and
            isinstance(host.get('llvm'),str) and host['llvm'].startswith('18.') and
            isinstance(host.get('hyperfine'),str) and host['hyperfine'].startswith('hyperfine '),'complete host metadata')
    require(data.get('capture_source')==CAPTURE and data.get('capture_sha256')==digest(CAPTURE.encode()),'capture wrapper')
    require(data.get('modes')==MODES and list(data['modes'])==list(MODES) and
            data.get('rounds')==ROUNDS and data.get('warmups')==1,'flags and schedule')
    cases=data.get('cases',[])
    require([(c.get('rows'),c.get('cols'),c.get('repeats')) for c in cases]==list(CASES),'case inventory')
    result=[]
    for ordinal,(case,(rows,cols,repeats)) in enumerate(zip(cases,CASES)):
        label=f'{rows}x{cols}'
        oracle=expected(rows,cols,repeats)
        require(case.get('row_sha256')==digest(source(rows,cols,repeats).encode()) and
                case.get('column_sha256')==digest(source(rows,cols,repeats,True).encode()) and
                case.get('expected_sha256')==digest(oracle),label+' source and oracle')
        binaries=case.get('binaries',{})
        require(set(binaries)==set(MODES)-{'python','numpy'} and all(sha(v) for v in binaries.values()),label+' binary inventory')
        ref=case.get('reference',{})
        require(sha(ref.get('binary_sha256')) and ref['binary_sha256']==binaries['direct-row'],label+' accepted binary')
        observation(ref,oracle,label+' accepted output')
        runs=case.get('mode_runs',[])
        require([r.get('mode') for r in runs]==order(ordinal),label+' mode order')
        times={}; walls={}
        for run in runs:
            mode=run['mode'];hf=run.get('hyperfine',{})
            raw=hf.get('times',[]);exits=hf.get('exit_codes',[])
            require(len(raw)==ROUNDS and all(type(t) in (float,int) and math.isfinite(t) and t>0 for t in raw) and
                    exits==[0]*ROUNDS and all(type(e) is int for e in exits),label+' Hyperfine samples')
            for name,want in [('mean',statistics.mean(raw)),('median',statistics.median(raw)),('stddev',statistics.stdev(raw)),('min',min(raw)),('max',max(raw))]:
                got=hf.get(name)
                require(type(got) in (float,int) and math.isclose(got,want,rel_tol=1e-9,abs_tol=1e-12),label+' Hyperfine statistics')
            cmd=shlex.split(hf.get('command',''))
            require(cmd and Path(cmd[0]).name=='capture',label+' capture command')
            if mode in ('python','numpy'):
                require(len(cmd)==7 and Path(cmd[2]).name=='rect_matvec.py' and cmd[3:]==[mode,str(rows),str(cols),str(repeats)],label+' Python command')
            else:
                require(len(cmd)==2 and Path(cmd[1]).name==mode,label+' native command')
            require(isinstance(run.get('hyperfine_stdout'),str) and isinstance(run.get('hyperfine_stderr'),str),label+' Hyperfine log')
            samples=run.get('samples',[])
            require([r.get('round') for r in samples]==list(range(-1,ROUNDS)),label+' sample inventory')
            warm=samples[0];elapsed=warm.get('kernel_seconds')
            require(isinstance(elapsed,str) and type(warm.get('returncode')) is int and warm['returncode']==0 and
                    warm.get('stderr_sha256')==digest(b'') and warm.get('output_sha256')==digest(oracle) and
                    'wall_ns' not in warm,label+' warmup')
            try:
                parse_output(elapsed.encode('ascii')+b'\n'+oracle,oracle)
            except (ValueError,UnicodeError):
                raise ValueError('rectangular matvec: '+label+' warmup timing') from None
            require(warm.get('stdout_sha256')==digest(elapsed.encode('ascii')+b'\n'+oracle),label+' warmup output')
            kernel=[]
            for i,r in enumerate(samples[1:]):
                require(r.get('wall_ns')==round(raw[i]*1e9),label+' Hyperfine process time')
                kernel.append(observation(r,oracle,label))
            times[mode]=dict(median=statistics.median(kernel),low=min(kernel),high=max(kernel),stddev=statistics.stdev(kernel),
                             process_ms=statistics.median(raw)*1e3,process_min_ms=min(raw)*1e3,process_stddev_ms=statistics.stdev(raw)*1e3)
        result.append(dict(rows=rows,cols=cols,repeats=repeats,times=times))
    return result
