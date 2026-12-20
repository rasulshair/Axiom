"""Replay the paired explicit SLP experiment without running a compiler."""
from pathlib import Path
import re
import statistics

from boundary_bench import CASES, ROUNDS, THREADS, digest, expected, source
from boundary_evidence import observation, sha
from slp_bench import MODES, SOURCES, order
from unroll_evidence import hot_counts


def require(condition, detail):
    if not condition:
        raise ValueError('SLP study: '+detail)


def validate(data, root=Path('.')):
    require(data.get('schema')==1 and re.fullmatch('[0-9a-f]{40}',data.get('parent_revision','')) and
            isinstance(data.get('utc'),str) and data['utc'].endswith('+00:00') and sha(data.get('compiler_sha256')),
            'provenance')
    sources=data.get('sources',{})
    require(set(sources)==set(SOURCES) and all(sha(v) for v in sources.values()),'provenance hashes')
    # Compiler sources can evolve after the measured checkpoint. The workload
    # and runner remain pinned here; the recorded compiler source hashes match
    # the historical measured tree and may be checked against that Git tree.
    require(all(sources[name]==digest((root/name).read_bytes()) for name in SOURCES[:3]),'workload hashes')
    host=data.get('host',{})
    require(type(host.get('core')) is int and host['core']>=0 and host.get('threads')==THREADS and
            all(isinstance(host.get(k),str) and host[k] for k in ('cpu','os','clang','python','numpy')),
            'host')
    require(data.get('modes')==MODES and data.get('rounds')==ROUNDS and data.get('warmups')==1,
            'schedule and flags')
    require([(c.get('n'),c.get('repeats')) for c in data.get('cases',[])]==list(CASES),'inventory')
    result=[]
    for ordinal,(case,(n,reps)) in enumerate(zip(data['cases'],CASES)):
        oracle=expected(n,reps);label=f'n={n}'
        require(case.get('source_sha256')==digest(source(n,reps).encode()) and
                case.get('expected_sha256')==digest(oracle),label+' expected source and output')
        require(set(case.get('binaries',{}))==set(MODES) and all(sha(v) for v in case['binaries'].values()),label+' binaries')
        samples=case.get('samples',[])
        inventory=[(r,pos,mode) for r in range(-1,ROUNDS) for pos,mode in enumerate(order(ordinal,r))]
        require([(s.get('round'),s.get('position'),s.get('mode')) for s in samples]==inventory,label+' sample inventory')
        times={mode:[] for mode in MODES}
        for row in samples:
            seconds=observation(row,oracle,label)
            if row['round']>=0:times[row['mode']].append(seconds)
        result.append(dict(n=n,repeats=reps,times={mode:dict(median=statistics.median(values),
                            low=min(values),high=max(values)) for mode,values in times.items()}))
    codegen=data.get('codegen',{})
    require(set(codegen)==set(MODES),'codegen inventory')
    counts={}
    for mode,artifacts in codegen.items():
        for kind in ('asm','ir'):
            raw=artifacts.get(kind)
            require(isinstance(raw,str) and raw and artifacts.get(kind+'_sha256')==digest(raw.encode()),mode+' '+kind)
        counts[mode]=hot_counts(artifacts['asm'],mode)
    return result,counts
