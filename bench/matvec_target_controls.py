#!/usr/bin/env python3
"""Matched native versus explicit AVX2 targets on existing rectangular inputs."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from boundary_bench import ACCEPTED, THREADS, digest, parse_output, revision
from matvec_schedule import (CPP, FAMILIES, LEVELS, MODES, ROUNDS, SAFETIES, counts,
                             expected, flags as schedule_flags, source, timed_region)
from saxpy_checked_composition import machine

ROOT = Path(__file__).resolve().parents[1]
SHAPES = ((31,33,256),(33,31,256))
TARGETS = ('native','avx2')
SOURCES = ('bench/matvec_target_controls.py','bench/matvec_schedule.py','bench/matvec_bench.py',
           'bench/boundary_bench.py','bench/saxpy_checked_composition.py',CPP)


def flags(shape, level, target, mode):
    opts = schedule_flags(shape,level,mode)
    if target == 'native':
        return opts
    if target != 'avx2':
        raise ValueError('target')
    i = opts.index('-march=native')
    opts[i:i+1] = (['-march=x86-64','-mavx2','-mno-avx512f'] if mode=='cpp' else ['-mavx2'])
    return opts


def order(round_id):
    pairs = [(s,l) for s in SHAPES for l in LEVELS]
    shift = (round_id+1)%len(pairs)
    pairs = pairs[shift:]+pairs[:shift]
    if round_id%2:
        pairs.reverse()
    both = [(target,mode) for mode in MODES for target in TARGETS]
    for i,(shape,level) in enumerate(pairs):
        shift = (round_id+1+3*i)%len(both)
        modes = both[shift:]+both[:shift]
        if round_id%2:
            modes.reverse()
        for target,mode in modes:
            yield shape,level,target,mode


def no_wide_registers(assembly):
    # Guard against accidentally selecting native AVX-512 register usage.
    # This is a textual check, not a complete ISA decoder.
    return not re.search(r'%(?:zmm[0-9]+|k[0-7])\b', assembly)


def record(compiler, reference, core, output):
    if revision(reference.parents[2])!=ACCEPTED or core not in os.sched_getaffinity(0):
        raise ValueError('reference or CPU pin')
    host=machine(core)
    if 'avx2' not in host['processor_flags']:
        raise ValueError('AVX2 unavailable on selected host')
    for checkout in (compiler.parents[2],reference.parents[2]):
        subprocess.run(['git','-C',checkout,'diff','--exit-code','HEAD','--',
                        'src','include','runtime','CMakeLists.txt','CMakePresets.json'],
                       check=True,capture_output=True)
    prior=json.loads((ROOT/'metrics/verification/matvec-schedule.json').read_bytes())
    provenance=dict(compiler_sha256=digest(compiler.read_bytes()),
                    reference_sha256=digest(reference.read_bytes()),
                    runtime_sha256=digest((compiler.parent/'libaxiom_rt.a').read_bytes()),
                    reference_runtime_sha256=digest((reference.parent/'libaxiom_rt.a').read_bytes()))
    if any(prior[k]!=v for k,v in provenance.items()):
        raise ValueError('compiler/runtime provenance changed')
    output.mkdir()
    artifacts=output/'artifacts';artifacts.mkdir()
    manifest=dict(schema=1,utc=datetime.now(timezone.utc).isoformat(),host=host,
                  compiler_revision=revision(compiler.parents[2]),accepted=ACCEPTED,
                  **provenance, runner_base_revision=revision(ROOT),
                  sources={p:digest((ROOT/p).read_bytes()) for p in SOURCES},
                  rounds=ROUNDS,warmups=1,cases=[])
    env=dict(os.environ,**THREADS)
    def run(cmd):
        start=perf_counter_ns()
        p=subprocess.run(['taskset','-c',str(core),*map(str,cmd)],env=env,
                         capture_output=True,timeout=120)
        elapsed=perf_counter_ns()-start
        if p.returncode:
            raise RuntimeError((cmd,p.returncode,p.stderr.decode(errors='replace')))
        return p,elapsed
    rows={}
    with TemporaryDirectory(prefix='axiom-matvec-target-') as tmp:
        work=Path(tmp);binaries={}
        for shape in SHAPES:
            src=work/('matvec-'+'-'.join(map(str,shape))+'.ax')
            src.write_text(source(*shape))
            for level in LEVELS:
                for target in TARGETS:
                    for mode in MODES:
                        ident='-'.join(map(str,shape))+f'-O{level}-{target}-{mode.replace(":","-")}'
                        opts=flags(shape,level,target,mode)
                        if mode=='cpp':
                            cmd=['clang++-18',*opts,ROOT/CPP]
                            ir,_=run([*cmd,'-S','-emit-llvm','-o','-'])
                            asm,_=run([*cmd,'-S','-o','-'])
                            remarks='';region='';remarks_llvm_sha256=None
                        else:
                            tool=reference if mode.startswith('accepted:') else compiler
                            cmd=[tool,src,*opts]
                            ir,_=run([*cmd,'--emit-llvm'])
                            asm,_=run([*cmd,'--emit-asm'])
                            marked,_=run([*cmd,'--emit-llvm','--remarks'])
                            if marked.stdout!=ir.stdout:
                                raise ValueError('remarks changed code')
                            remarks=marked.stderr.decode();remarks_llvm_sha256=digest(marked.stdout)
                            region=timed_region(asm.stdout.decode())
                        if ir.stderr or asm.stderr:
                            raise ValueError('unexpected emission diagnostic')
                        if target=='avx2' and not no_wide_registers(asm.stdout.decode()):
                            raise ValueError('AVX-512 register syntax in AVX2 build')
                        for suffix,data in (('.ll',ir.stdout),('.s',asm.stdout),('.remarks',remarks.encode())):
                            (artifacts/(ident+suffix)).write_bytes(data)
                        exe=work/ident
                        build,_=run([*cmd,'-o',exe])
                        if build.stdout or build.stderr:
                            raise ValueError('unexpected build output')
                        k=shape,level,target,mode;binaries[k]=exe
                        rows[k]=dict(shape=shape,level=level,target=target,mode=mode,flags=opts,
                                     source_sha256=digest(src.read_bytes()),oracle_sha256=digest(expected(*shape)),
                                     binary_sha256=digest(exe.read_bytes()),llvm_sha256=digest(ir.stdout),
                                     asm_sha256=digest(asm.stdout),remarks=remarks,remarks_llvm_sha256=remarks_llvm_sha256,timed_assembly=region,
                                     timed_counts=counts(region) if region else None,
                                     no_wide_registers=no_wide_registers(asm.stdout.decode()),samples=[])
        for shape in SHAPES:
            for level in LEVELS:
                for target in TARGETS:
                    for safety in SAFETIES:
                        a=rows[shape,level,target,'accepted:'+safety]
                        d=rows[shape,level,target,'direct:'+safety]
                        if any(a[k]!=d[k] for k in ('binary_sha256','llvm_sha256','asm_sha256')):
                            raise ValueError('accepted/direct artifact mismatch')
        for r in range(-1,ROUNDS):
            checkpoint=[]
            for pos,k in enumerate(order(r)):
                p,wall=run([binaries[k]])
                if p.stderr:
                    raise ValueError('native stderr')
                t=parse_output(p.stdout,expected(*k[0]))
                sample=dict(round=r,position=pos,returncode=p.returncode,stderr=p.stderr.decode(),
                            stdout=p.stdout.decode('ascii'),kernel_seconds=t,wall_ns=wall)
                rows[k]['samples'].append(sample)
                checkpoint.append(dict(shape=k[0],level=k[1],target=k[2],mode=k[3],**sample))
            (output/f'round-{r}.json').write_text(json.dumps(checkpoint,separators=(',',':'))+'\n')
            print(f'PASS target round {r}: {len(checkpoint)} full outputs',flush=True)
        for shape in SHAPES:
            for level in LEVELS:
                for target in TARGETS:
                    name='-'.join(map(str,shape))+f'-O{level}-{target}.json'
                    raw=(json.dumps([rows[shape,level,target,m] for m in MODES],separators=(',',':'))+'\n').encode()
                    (output/name).write_bytes(raw)
                    manifest['cases'].append(dict(shape=shape,level=level,target=target,name=name,sha256=digest(raw)))
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compiler',type=Path,required=True)
    p.add_argument('--reference',type=Path,required=True)
    p.add_argument('--core',type=int,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    record(a.compiler.resolve(),a.reference.resolve(),a.core,a.output.resolve())
