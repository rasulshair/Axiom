#!/usr/bin/env python3
"""Measure compiled complete-pass kernels with observed team setup and teardown."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'bench'))
sys.path.insert(0, str(ROOT/'scripts'))
from measure_compiled_parallel import source, expected, TRIALS
from measure_parallel import host_info

FLAGS=['--via-ir','--no-inline','-O3','--ir-cprop','--ir-dse','--ir-slp','--ir-unroll=late']
EXTENTS=(1024,1000000)
WORKERS=(1,2,4,8)
ROUNDS=4
SOURCES=('bench/measure_compiled_team.py','bench/cpp/compiled_team_observer.c',
         'bench/measure_compiled_parallel.py','bench/measure_parallel.py',
         'runtime/axiom_rt.c','runtime/axiom_parallel.c','runtime/axiom_parallel.h')
LINK=['-pthread','-lm','-Wl,--wrap=ax_team_create','-Wl,--wrap=ax_team_destroy']
PAIR=re.compile(r'axiom-bench-team requested=(\d+) actual=(\d+) creates=(\d+) destroys=(\d+) same_team=(\d+) success=(\d+) setup_ns=(\d+) teardown_ns=(\d+)\n')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def parse(raw, stderr, n, requested, wall):
    checksum,answer=expected(n)
    lines=raw.splitlines(keepends=True)
    if len(lines)!=3*(TRIALS+1)+n:
        raise ValueError('output inventory')
    samples=[]
    for t in range(TRIALS+1):
        a,b,c=lines[t*3:t*3+3]
        seconds=float(a)
        if not (0<seconds<=wall/1e9 and int(b)==0 and float(c)==checksum):
            raise ValueError('kernel sample or numerical check')
        samples.append(seconds)
    observed=b''.join(lines[(TRIALS+1)*3:])
    if observed!=answer:
        raise ValueError('full output oracle')
    if requested==1:
        if stderr:
            raise ValueError('serial route constructed team')
        team=None
    else:
        match=PAIR.fullmatch(stderr)
        if not match:
            raise ValueError('missing or invalid actual worker lifecycle')
        req,actual,creates,destroys,stable,ok,setup,teardown=map(int,match.groups())
        if (req,actual,creates,destroys,stable,ok)!=(requested,requested,1,1,1,1):
            raise ValueError('unexpected fallback or team lifecycle')
        if not (0<setup<wall and 0<teardown<wall):
            raise ValueError('invalid setup/teardown time')
        team=dict(requested=req,actual=actual,creates=creates,destroys=destroys,same_team=stable,
                  success=ok,setup_ns=setup,teardown_ns=teardown)
    if sum(samples)*1e9+(team['setup_ns']+team['teardown_ns'] if team else 0)>wall:
        raise ValueError('impossible elapsed times')
    return dict(first_seconds=samples[0],steady_seconds=samples[1:],
                team=team,stdout_sha256=digest(raw),output_sha256=digest(observed),
                raw_timing_lines=b''.join(lines[:(TRIALS+1)*3]).decode(),stderr=stderr)


def checked(args):
    proc=subprocess.run(args,capture_output=True,timeout=180,check=True)
    if proc.stderr:
        raise RuntimeError(proc.stderr.decode(errors='replace'))
    return proc.stdout


def run(compiler,output,raw_dir):
    if output.exists() or raw_dir.exists():
        raise FileExistsError('choose unused output paths')
    available=sorted(os.sched_getaffinity(0))
    cpus=available[:8]
    workers=[w for w in WORKERS if w<=len(cpus)]
    if len(workers)<2:
        raise ValueError('need two available CPUs')
    os.sched_setaffinity(0,cpus)
    wrapper=ROOT/'bench/cpp/compiled_team_observer.c'
    provenance=json.loads((ROOT/'metrics/verification/ubuntu-20261230-multi-dispatch-provenance.json').read_text())
    if (provenance['compiler_sha256'] != digest(compiler.read_bytes()) or
        provenance['runtime_sha256'] != digest((compiler.parent/'libaxiom_parallel_rt.a').read_bytes())):
        raise ValueError('installed compiler/runtime mismatch')
    checked(['git','-C',ROOT,'diff','--exit-code',provenance['compiler_revision'],'--','src','include','runtime'])
    install_log=(ROOT/'metrics/verification/ubuntu-20261230-multi-dispatch-install.log').read_text()
    serial_sha=digest((compiler.parent/'libaxiom_rt.a').read_bytes())
    if f'{serial_sha}  dec30-multi-parallel-install/bin/libaxiom_rt.a' not in install_log.splitlines():
        raise ValueError('installed serial runtime mismatch')
    raw_dir.mkdir()
    header=dict(schema=1,kind='header',utc=datetime.now(timezone.utc).isoformat(),
                compiler_revision=provenance['compiler_revision'],compiler_tree=provenance['compiler_tree'],
                installed_compiler_sha256=digest(compiler.read_bytes()),
                runtime_sha256={name:digest((compiler.parent/name).read_bytes())
                     for name in ('libaxiom_rt.a','libaxiom_parallel_rt.a')},
                source_hashes={path:digest((ROOT/path).read_bytes()) for path in SOURCES},
                host=host_info(cpus,available),flags=FLAGS,link_flags=LINK,extents=list(EXTENTS),
                workers=workers,rounds=ROUNDS,trials=TRIALS,
                compiler_version=checked([compiler,'--version']).decode().strip(),
                clang_version=checked(['clang-18','--version']).decode().splitlines()[0])
    rows=[header]
    with tempfile.TemporaryDirectory(prefix='axiom observed team ') as folder:
        work=Path(folder)
        wrapper_obj=work/'observer.o'
        checked(['clang-18','-std=c11','-O3','-Wall','-Wextra','-Wpedantic','-Werror',
                 '-c',wrapper,'-o',wrapper_obj])
        for n in EXTENTS:
            src=work/f'kernel-{n}.ax'
            src.write_text(source(n))
            programs={}
            for w in workers:
                exe=work/f'kernel-{n}-{w}'
                obj=exe.with_suffix('.o')
                flags=[*FLAGS,'--parallel-workers',str(w)]
                raw_ir=checked([compiler,src,*flags,'--emit-llvm'])
                calls=[line for line in raw_ir.splitlines() if b'call ' in line and b'@ax_team_run(' in line]
                if w>1:
                    if len(calls)!=1 or b'@ax.parallel.kernel.' not in calls[0]:
                        raise ValueError('missing unique timer kernel dispatch')
                elif calls or b'@ax_team_create(' in raw_ir:
                    raise ValueError('serial IR contains team operations')
                checked([compiler,src,*flags,'-c','-o',obj])
                checked(['clang-18',obj,wrapper_obj,compiler.parent/'libaxiom_rt.a',
                         compiler.parent/'libaxiom_parallel_rt.a',*LINK,'-o',exe])
                (raw_dir/f'{n}-{w}.ll.gz').write_bytes(gzip.compress(raw_ir,mtime=0))
                programs[w]=(exe,digest(exe.read_bytes()),digest(obj.read_bytes()),digest(raw_ir))
            rows.append(dict(kind='case',n=n,source_sha256=digest(src.read_bytes())))
            for rnd in range(ROUNDS):
                order=workers[rnd%len(workers):]+workers[:rnd%len(workers)]
                for pos,w in enumerate(order):
                    exe,binary_sha,obj_sha,ir_sha=programs[w]
                    start=time.monotonic_ns()
                    native=subprocess.run([exe],capture_output=True,timeout=180,check=True)
                    wall=time.monotonic_ns()-start
                    got=parse(native.stdout,native.stderr.decode(),n,w,wall)
                    key=f'{n}-{w}-{rnd}'
                    (raw_dir/(key+'.stdout.gz')).write_bytes(gzip.compress(native.stdout,mtime=0))
                    (raw_dir/(key+'.stderr')).write_bytes(native.stderr)
                    rows.append(dict(kind='sample',n=n,workers=w,round=rnd,position=pos,
                                     binary_sha256=binary_sha,object_sha256=obj_sha,ir_sha256=ir_sha,
                                     wall_ns=wall,**got))
                    print(f'PASS {key} actual={w}',flush=True)
    from compiled_team_evidence import validate
    validate(rows,raw_dir)
    with output.open('x') as stream:
        for row in rows:
            stream.write(json.dumps(row,separators=(',',':'))+'\n')
    print(f'PASS {len(rows)-1-len(EXTENTS)} process observations')


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('raw_dir',type=Path)
    args=parser.parse_args()
    run(args.compiler.resolve(),args.output.resolve(),args.raw_dir.resolve())
