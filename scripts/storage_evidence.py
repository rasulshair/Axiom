"""Replay storage-control timings and actual ELF section sizes."""
from pathlib import Path
import re
import statistics

from boundary_bench import CASES, ROUNDS, THREADS, digest, expected, source
from boundary_evidence import observation, sha
from storage_bench import MODES, SOURCES, order
from unroll_evidence import hot_counts


def require(condition, detail):
    if not condition:
        raise ValueError('storage control: '+detail)


def text_size(raw):
    hits=re.findall(r'(?m)^\.text\s+([0-9]+)\s+[0-9]+\s*$',raw)
    require(len(hits)==1 and int(hits[0])>0,'invalid .text section size')
    return int(hits[0])


def validate(record, root=Path('.')):
    require(record.get('schema')==1 and re.fullmatch('[0-9a-f]{40}',record.get('revision','')) and
            isinstance(record.get('utc'),str) and record['utc'].endswith('+00:00') and
            sha(record.get('compiler_sha256')) and isinstance(record.get('size_tool'),str) and record['size_tool'],
            'provenance')
    require(record.get('sources')=={p:digest((root/p).read_bytes()) for p in SOURCES},'source hashes')
    host=record.get('host',{})
    require(type(host.get('core')) is int and host['core']>=0 and host.get('threads')==THREADS and
            all(isinstance(host.get(k),str) and host[k] for k in ('cpu','os','clang','python','numpy')),'host')
    require(record.get('modes')==MODES and record.get('rounds')==ROUNDS and record.get('warmups')==1,
            'schedule and flags')
    require([(c.get('n'),c.get('repeats')) for c in record.get('cases',[])]==list(CASES),'inventory')
    result=[];counts={}
    for ordinal,(case,(n,reps)) in enumerate(zip(record['cases'],CASES)):
        oracle=expected(n,reps);label=f'n={n}'
        require(case.get('source_sha256')==digest(source(n,reps).encode()) and
                case.get('expected_sha256')==digest(oracle),label+' source and oracle')
        artifacts=case.get('artifacts',{})
        require(set(artifacts)==set(MODES),label+' modes')
        sizes={}
        for mode,artifact in artifacts.items():
            require(sha(artifact.get('binary_sha256')),label+' binary hash')
            raw=artifact.get('size')
            require(isinstance(raw,str),label+' section size')
            sizes[mode]=text_size(raw)
            require(artifact.get('size_sha256')==digest(raw.encode()),label+' size digest')
            if n==32:
                for kind,reason in [('asm','assembly'),('ir','IR')]:
                    code=artifact.get(kind)
                    require(isinstance(code,str) and code and artifact.get(kind+'_sha256')==digest(code.encode()),
                            label+' '+reason+' digest')
                counts[mode]=hot_counts(artifact['asm'],'cpp' if mode.startswith('cpp') else mode)
        rows=case.get('samples',[])
        inventory=[(r,pos,m) for r in range(-1,ROUNDS) for pos,m in enumerate(order(ordinal,r))]
        require([(r.get('round'),r.get('position'),r.get('mode')) for r in rows]==inventory,label+' sample inventory')
        times={m:[] for m in MODES}
        for row in rows:
            seconds=observation(row,oracle,label)
            if row['round']>=0:times[row['mode']].append(seconds)
        result.append(dict(n=n,repeats=reps,sizes=sizes,times={m:dict(median=statistics.median(v),
                                      low=min(v),high=max(v)) for m,v in times.items()}))
    return result,counts
