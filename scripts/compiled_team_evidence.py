#!/usr/bin/env python3
"""Replay observed-team timing evidence against actual archived bytes."""
import gzip
import json
import statistics
import zipfile
from datetime import datetime
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'bench'))
import measure_compiled_team as m


def require(condition,message):
    if not condition:
        raise ValueError(message)


def validate(record,raw_dir,root=ROOT):
    root=Path(root)
    raw_dir=Path(raw_dir)
    if raw_dir.is_dir():
        artifacts={file.name:file.read_bytes() for file in raw_dir.iterdir()}
    else:
        with zipfile.ZipFile(raw_dir) as archive:
            names=archive.namelist()
            require(len(names)==len(set(names)) and all('/' not in name for name in names),'raw artifact inventory')
            artifacts={name:archive.read(name) for name in names}
    h=record[0]
    require(h['kind']=='header' and h['schema']==1 and
            datetime.fromisoformat(h['utc']).utcoffset() is not None,'header')
    require(h['flags']==m.FLAGS and h['link_flags']==m.LINK and
            list(h['extents'])==list(m.EXTENTS) and h['rounds']==m.ROUNDS and h['trials']==m.TRIALS,'protocol')
    require(h['source_hashes']=={path:m.digest((root/path).read_bytes()) for path in m.SOURCES},'source provenance')
    provenance=json.loads((root/'metrics/verification/ubuntu-20261230-multi-dispatch-provenance.json').read_text())
    require(h['compiler_revision']==provenance['compiler_revision'] and h['compiler_tree']==provenance['compiler_tree']
            and h['installed_compiler_sha256']==provenance['compiler_sha256'] and
            h['runtime_sha256']['libaxiom_parallel_rt.a']==provenance['runtime_sha256'],'install provenance')
    install_log=(root/'metrics/verification/ubuntu-20261230-multi-dispatch-install.log').read_text()
    require(provenance['install_log_sha256']==m.digest(install_log.encode()) and
            f"{h['runtime_sha256']['libaxiom_rt.a']}  dec30-multi-parallel-install/bin/libaxiom_rt.a" in install_log.splitlines(),
            'serial runtime provenance')
    require('18.1.' in h['compiler_version'] and '18.1.' in h['clang_version'],'toolchain provenance')
    affinity=h['host']['affinity']
    workers=[w for w in m.WORKERS if w<=len(affinity)]
    require(affinity==sorted(set(affinity)) and affinity==sorted(h['host']['available_cpus'])[:8]
            and h['workers']==workers and len(workers)>=2
            and sorted(t['cpu'] for t in h['host']['topology'])==affinity
            and all(type(cpu) is int and cpu>=0 for cpu in affinity)
            and h['host']['architecture']=='x86_64','pinned worker protocol')
    expected_order=[]
    for n in m.EXTENTS:
        expected_order.append(('case',n,None,None,None))
        for rnd in range(m.ROUNDS):
            order=workers[rnd%len(workers):]+workers[:rnd%len(workers)]
            expected_order.extend(('sample',n,w,rnd,pos) for pos,w in enumerate(order))
    actual_order=[(x['kind'],x['n'],x.get('workers'),x.get('round'),x.get('position')) for x in record[1:]]
    require(actual_order==expected_order,'missing duplicate or reordered observations')
    filenames=set()
    binary_keys={}
    for row in record[1:]:
        n=row['n']
        if row['kind']=='case':
            require(row['source_sha256']==m.digest(m.source(n).encode()),'source fingerprint')
            continue
        w,rnd=row['workers'],row['round']
        key=f'{n}-{w}-{rnd}'
        stdout=key+'.stdout.gz';stderr=key+'.stderr';irfile=f'{n}-{w}.ll.gz'
        filenames.update((stdout,stderr,irfile))
        require(all(name in artifacts for name in (stdout,stderr,irfile)),'raw artifact inventory')
        raw=gzip.decompress(artifacts[stdout])
        err=artifacts[stderr].decode()
        ir=gzip.decompress(artifacts[irfile])
        calls=[line for line in ir.splitlines() if b'call ' in line and b'@ax_team_run(' in line]
        require((len(calls)==1 and b'@ax.parallel.kernel.' in calls[0]) if w>1 else
                (not calls and b'@ax_team_create(' not in ir),'actual dispatch IR')
        require(row['ir_sha256']==m.digest(ir),'IR fingerprint')
        pair=(row['object_sha256'],row['binary_sha256'])
        require(all(isinstance(v,str) and len(v)==64 and all(c in '0123456789abcdef' for c in v) for v in pair),'compiled object/binary fingerprint')
        require(binary_keys.setdefault((n,w),pair)==pair,'changed executable within cohort')
        result=m.parse(raw,err,n,w,row['wall_ns'])
        require(all(row[k]==v for k,v in result.items()),'raw numerical, timing or lifecycle evidence')
    require(filenames==set(artifacts),'raw artifact inventory')
    return len(binary_keys),len(record)-1-len(m.EXTENTS)


def table(record,raw_dir,root=ROOT):
    binaries,observations=validate(record,raw_dir,root)
    header=record[0]
    result={}
    for n in header['extents']:
        for w in header['workers']:
            rows=[x for x in record[1:] if x['kind']=='sample' and x['n']==n and x['workers']==w]
            def distribution(values):
                return (statistics.median(values),min(values),max(values))
            first=distribution([r['first_seconds']*1e6 for r in rows])
            steady=distribution([t*1e6 for r in rows for t in r['steady_seconds']])
            setup=distribution([r['team']['setup_ns']/1e3 for r in rows]) if w>1 else None
            teardown=distribution([r['team']['teardown_ns']/1e3 for r in rows]) if w>1 else None
            result[(n,w)]=dict(first=first,steady=steady,setup=setup,teardown=teardown,
                               ratio=steady[0]/(steady[0] if w==1 else result[(n,1)]['steady'][0]))
    return header,binaries,observations,result


if __name__=='__main__':
    rows=[json.loads(line) for line in Path(sys.argv[1]).read_text().splitlines()]
    print('PASS actual compiled observation archive',validate(rows,Path(sys.argv[2])))
