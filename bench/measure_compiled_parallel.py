#!/usr/bin/env python3
"""Measure verified compiled Axiom kernels with explicit worker counts."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time
from datetime import datetime,timezone

ROOT=Path(__file__).resolve().parents[1]
EXTENTS=(1024,1000000)
WORKERS=(1,2,4,8)
ROUNDS=4
TRIALS=5
FLAGS=['--via-ir','--no-inline','-O3']
SOURCES=('src/irgen/lower.cpp','src/ir/parallel.cpp','src/driver/main.cpp',
         'src/backend/backend.cpp','include/axiom/backend.hpp',
         'runtime/axiom_parallel.c','runtime/axiom_parallel.h','runtime/axiom_rt.c',
         'src/backend/pipeline.cpp','bench/measure_parallel.py',
         'bench/measure_compiled_parallel.py')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def source(n):
    # Reset and verification intentionally use noncanonical while loops,
    # preserving serial first touch and checking every element outside time.
    return f'''fn kernel(a:[f64;{n}],b:[f64;{n}],out:mut [f64;{n}]) {{
    for i in 0..{n} {{ out[i] = a[i]+2.0*b[i]; }}
}}
fn main()->i64 {{
    let mut a:[f64;{n}];let mut b:[f64;{n}];let mut out:[f64;{n}];
    for i in 0..{n} {{a[i]=(i%7) as f64;b[i]=(i%5) as f64;}}
    for trial in 0..{TRIALS+1} {{
        let mut j=0;while j<{n} {{out[j]=-1.0;j=j+1;}}
        let start=clock();kernel(a,b,out);let elapsed=clock()-start;
        let mut bad=0;let mut checksum=0.0;let mut k=0;
        while k<{n} {{
            if out[k] != ((k%7+2*(k%5)) as f64) {{bad=bad+1;}}
            checksum=checksum+out[k];k=k+1;
        }}
        print(elapsed);print(bad);print(checksum);
    }}
    let mut i=0;while i<{n} {{print(out[i]);i=i+1;}}
    return 0;
}}'''


def expected(n):
    period=[i%7+2*(i%5) for i in range(35)]
    blocks,tail=divmod(n,35)
    checksum=blocks*sum(period)+sum(period[:tail])
    raw=(''.join(str(x)+'\n' for x in period)*blocks+
         ''.join(str(x)+'\n' for x in period[:tail])).encode()
    return checksum,raw


def run(args,**kw):
    r=subprocess.run(args,capture_output=True,check=True,timeout=180,**kw)
    if r.stderr: raise RuntimeError(r.stderr.decode(errors='replace'))
    return r.stdout


def measure(compiler,output,raw_dir):
    os.chdir(ROOT)
    cpus=sorted(os.sched_getaffinity(0))[:8]
    workers=[w for w in WORKERS if w<=len(cpus)]
    if len(workers)<2: raise RuntimeError('at least two available CPUs required')
    sys_path=str(ROOT/'bench')
    import sys
    sys.path.insert(0,sys_path)
    from measure_parallel import host_info
    available=sorted(os.sched_getaffinity(0))
    host=host_info(cpus,available)
    os.sched_setaffinity(0,cpus)
    h=dict(kind='header',schema=1,utc=datetime.now(timezone.utc).isoformat(),
           revision=run(['git','rev-parse','HEAD']).decode().strip(),
           compiler_sha256=digest(compiler.read_bytes()),compiler_version=run([str(compiler),'--version']).decode().strip(),
           source_hashes={p:digest(Path(p).read_bytes()) for p in SOURCES},
           flags=FLAGS,extents=list(EXTENTS),workers=workers,rounds=ROUNDS,trials=TRIALS,host=host)
    records=[h]
    with tempfile.TemporaryDirectory(prefix='axiom-parallel-native-') as tmp:
        tmp=Path(tmp)
        for n in EXTENTS:
            src=tmp/f'kernel-{n}.ax';src.write_text(source(n))
            programs={}
            for w in workers:
                path=tmp/f'k-{n}-{w}'
                flags=[*FLAGS,'--parallel-workers',str(w)]
                ir=run([str(compiler),str(src),*flags,'--emit-llvm'])
                marker=b'@ax_team_run'
                if (w>1)!=(marker in ir): raise ValueError('unexpected serial/parallel IR route')
                if w>1 and (b'@ax.parallel.kernel.' not in ir or ir.count(b'call zeroext i1 @ax_team_run')!=1):
                    raise ValueError('unexpected outlined kernel count')
                run([str(compiler),str(src),*flags,'-o',str(path)])
                programs[w]=(path,digest(path.read_bytes()),digest(ir))
            checksum,expected_bytes=expected(n)
            records.append(dict(kind='case',n=n,source_sha256=digest(src.read_bytes()),
                                expected_checksum=checksum,expected_output_sha256=digest(expected_bytes)))
            for rnd in range(ROUNDS):
                rotate=rnd%len(workers)
                for pos,w in enumerate(workers[rotate:]+workers[:rotate]):
                    path,binary_sha,ir_sha=programs[w]
                    start=time.monotonic_ns();raw=run([str(path)]);wall=time.monotonic_ns()-start
                    lines=raw.splitlines(keepends=True)
                    samples=[]
                    for t in range(TRIALS+1):
                        a,b,c=lines[t*3:t*3+3]
                        duration=float(a);bad=int(b);total=float(c)
                        if not (0<duration<=wall/1e9 and bad==0 and total==checksum):
                            raise ValueError('wrong kernel timing or per-element verification')
                        samples.append(duration)
                    result=b''.join(lines[(TRIALS+1)*3:])
                    if result!=expected_bytes: raise ValueError('incorrect complete output')
                    filename=f'{n}-{w}-{rnd}.stdout'
                    raw_dir.mkdir(parents=True,exist_ok=True)
                    with (raw_dir/filename).open('xb') as f:f.write(raw)
                    records.append(dict(kind='sample',n=n,workers=w,round=rnd,position=pos,
                                        binary_sha256=binary_sha,ir_sha256=ir_sha,wall_ns=wall,
                                        first_seconds=samples[0],steady_seconds=samples[1:],
                                        output_sha256=digest(result),raw_stdout_sha256=digest(raw),
                                        raw_timing_lines=b''.join(lines[:(TRIALS+1)*3]).decode()))
    with output.open('x') as f:
        for row in records:f.write(json.dumps(row,separators=(',',':'))+'\n')
    print(f'{len(records)-1-len(EXTENTS)} verified compiled process observations saved')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('compiler',type=Path)
    p.add_argument('output',type=Path)
    p.add_argument('raw_dir',type=Path)
    a=p.parse_args()
    measure(a.compiler.resolve(),a.output.resolve(),a.raw_dir.resolve())
