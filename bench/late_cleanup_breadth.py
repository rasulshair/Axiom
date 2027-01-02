#!/usr/bin/env python3
"""Broaden late-clean comparison to existing numerical workload identities."""
import argparse
from datetime import datetime,timezone
import gzip
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import time

from boundary_bench import ACCEPTED, THREADS, digest, parse_output, revision
import boundary_bench as saxpy
import dot_bench as dot
import matvec_bench as matvec
import stencil_bench as stencil
from saxpy_checked_composition import machine,run
from saxpy_late_cleanup import flags as schedule_flags

ROOT=Path(__file__).resolve().parents[1]
# Prior measured inputs cover storage boundaries, order-dependent dot,
# strided rectangular matvec and halo stencil; same shapes/repetitions.
CASES=(('saxpy',(2049,128)),('saxpy',(8193,32)),
       ('dot',(33,16384)),('dot',(129,4096)),
       ('matvec',(33,31,256)),('matvec',(64,129,32)),
       ('stencil',(33,10)),('stencil',(129,10)))
LEVELS=(2,3)
FAMILIES=('accepted','direct','late','clean')
SAFETIES=('checked','unchecked')
MODES=('cpp',)+tuple(f'{family}:{safety}' for safety in SAFETIES for family in FAMILIES)
ROUNDS=10
SOURCES=('bench/late_cleanup_breadth.py','bench/boundary_bench.py','bench/dot_bench.py',
         'bench/matvec_bench.py','bench/stencil_bench.py','bench/saxpy_checked_composition.py',
         'bench/saxpy_late_cleanup.py',saxpy.CPP,dot.CPP,matvec.CPP,stencil.CPP)


def spec(family,args):
    if family=='saxpy':
        assert args in saxpy.CASES
        module=saxpy;defines=[f'-DEXTENT={args[0]}',f'-DREPEATS={args[1]}']
    elif family=='dot':
        assert args in dot.CASES
        module=dot;defines=[f'-DEXTENT={args[0]}',f'-DREPEATS={args[1]}']
    elif family=='matvec':
        assert args in matvec.CASES
        module=matvec;defines=[f'-DROWS={args[0]}',f'-DCOLS={args[1]}',f'-DREPEATS={args[2]}']
    elif family=='stencil':
        assert args in stencil.CASES
        module=stencil;defines=[f'-DHEIGHT={stencil.HEIGHT}',f'-DEXTENT={args[0]}',f'-DSTEPS={args[1]}']
    else:raise ValueError(family)
    return module.source(*args),module.expected(*args),module.CPP,defines


def flags(level,mode,defines):
    if mode=='cpp':
        return ['-std=c++20',f'-O{level}','-march=native','-ffp-contract=off',*defines]
    family,safety=mode.split(':')
    return schedule_flags(0,level,f'{("direct" if family=="accepted" else family)}:{safety}')


def order(index):
    cases=[(f,args,l) for f,args in CASES for l in LEVELS]
    offset=(index+1)%len(cases)
    cases=cases[offset:]+cases[:offset]
    if index%2:cases.reverse()
    for ordinal,case in enumerate(cases):
        offset=(index+1+ordinal*3)%len(MODES)
        modes=MODES[offset:]+MODES[:offset]
        if index%2:modes=tuple(reversed(modes))
        for mode in modes:yield (*case,mode)


def record(compiler,reference,core,output):
    if revision(reference.parents[2])!=ACCEPTED or output.exists():
        raise ValueError('reference revision or existing output')
    partial=output.with_suffix('.partial.json.gz')
    if partial.exists() or core not in os.sched_getaffinity(0):raise ValueError('partial or core')
    for checkout in (reference.parents[2],compiler.parents[2]):
        run(['git','-C',checkout,'diff','--exit-code','HEAD','--',
             'src','include','runtime','CMakeLists.txt','CMakePresets.json'])
    data=dict(schema=1,utc=datetime.now(timezone.utc).isoformat(),accepted=ACCEPTED,
              compiler_revision=revision(compiler.parents[2]),compiler_sha256=digest(compiler.read_bytes()),
              reference_sha256=digest(reference.read_bytes()),
              runtime_sha256=digest((compiler.parent/'libaxiom_rt.a').read_bytes()),
              reference_runtime_sha256=digest((reference.parent/'libaxiom_rt.a').read_bytes()),
              sources={p:digest((ROOT/p).read_bytes()) for p in SOURCES},
              host=machine(core),rounds=ROUNDS,warmups=1,cases=[],observations=[])
    def checkpoint():
        partial.write_bytes(gzip.compress((json.dumps(data,separators=(',',':'))+'\n').encode(),mtime=0))
    with TemporaryDirectory(prefix='axiom-clean-breadth-') as tmp:
        folder=Path(tmp);src=folder/'case.ax';binaries={};oracles={};rows={}
        for family,args in CASES:
            program,oracle,cpp,defines=spec(family,args)
            src.write_text(program);oracles[family,args]=oracle
            row=dict(family=family,args=args,source_sha256=digest(src.read_bytes()),
                     cpp_sha256=digest((ROOT/cpp).read_bytes()),expected_sha256=digest(oracle),modes=[])
            for level in LEVELS:
                for mode in MODES:
                    opts=flags(level,mode,defines)
                    binary=folder/f'{family}-{"-".join(map(str,args))}-{level}-{mode}'
                    if mode=='cpp':
                        cmd=['clang++-18',*opts,ROOT/cpp]
                        ir=run([*cmd,'-S','-emit-llvm','-o','-'])
                        asm=run([*cmd,'-S','-o','-'])
                    else:
                        tool=reference if mode.startswith('accepted:') else compiler
                        cmd=[tool,src,*opts]
                        ir=run([*cmd,'--emit-llvm']);asm=run([*cmd,'--emit-asm'])
                    if ir.stderr or asm.stderr or run([*cmd,'-o',binary]).stderr:raise ValueError('build diagnostic')
                    binaries[family,args,level,mode]=binary
                    row['modes'].append(dict(level=level,mode=mode,flags=opts,
                        binary_sha256=digest(binary.read_bytes()),llvm_sha256=digest(ir.stdout),asm_sha256=digest(asm.stdout)))
            data['cases'].append(row);rows[family,args]=row
            checkpoint();print(f'PASS builds {family} {args}',flush=True)
        for r in range(-1,ROUNDS):
            for i,(family,args,level,mode) in enumerate(order(r)):
                start=time.perf_counter_ns()
                p=subprocess.run(['taskset','-c',str(core),str(binaries[family,args,level,mode])],
                    env=dict(os.environ,**THREADS),capture_output=True,timeout=120)
                wall=time.perf_counter_ns()-start
                if p.returncode or p.stderr:raise ValueError('failed native process')
                elapsed=parse_output(p.stdout,oracles[family,args])
                timer,_,suffix=p.stdout.partition(b'\n')
                row=rows[family,args]
                # Keep one actual full numerical suffix per identical shape, not
                # generated text: every process output is independently validated.
                if 'actual_output' not in row:row['actual_output']=suffix.decode('ascii')
                if row['actual_output'].encode()!=suffix:raise ValueError('changed output')
                data['observations'].append(dict(round=r,position=i,family=family,args=args,level=level,mode=mode,
                    returncode=p.returncode,stderr=p.stderr.decode(),timer=timer.decode('ascii'),
                    kernel_seconds=elapsed,stdout_sha256=digest(p.stdout),wall_ns=wall))
            checkpoint();print(f'PASS round {r}: {len(binaries)} full native outputs',flush=True)
    with output.open('xb') as f:f.write(partial.read_bytes())
    partial.unlink()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compiler',type=Path,required=True)
    p.add_argument('--reference',type=Path,required=True)
    p.add_argument('--core',type=int,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    record(a.compiler.resolve(),a.reference.resolve(),a.core,a.output.resolve())
