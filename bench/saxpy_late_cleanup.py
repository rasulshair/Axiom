#!/usr/bin/env python3
"""Matched serial post-unroll cleanup; preserve full numerical and trap outputs."""
import argparse
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from boundary_bench import digest, revision
from saxpy_checked_composition import (CASES, CPP, REPEATS, ROUNDS, ROOT, cpp_program,
                                       machine, observe, program, run, trap_expected,
                                       trap_program)
from saxpy_runtime_control import expected
from saxpy_padding_study import static_counts

SAFETIES = ('checked', 'unchecked')
FAMILIES = ('direct', 'late', 'clean', 'rse', 'rse-clean')
MODES = ('cpp',) + tuple(f'{family}:{safety}' for safety in SAFETIES for family in FAMILIES)
PREVIOUS = ('direct', 'graph', 'none', 'late', 'rse')
BASELINE = 'd19972b32bbec8cbf02f45ddb3290ed58f4fdefd'
SOURCES = ('bench/saxpy_late_cleanup.py', 'bench/saxpy_checked_composition.py',
           'bench/saxpy_runtime_control.py', 'bench/saxpy_padding_study.py',
           'bench/saxpy_store_study.py', 'bench/boundary_bench.py', 'bench/matvec_bench.py', CPP,
           'src/backend/pipeline.cpp', 'src/driver/main.cpp', 'include/axiom/backend.hpp',
           'CMakeLists.txt', 'axiom')


def flags(n, level, mode):
    out = [f'-O{level}', '-march=native']
    if mode == 'cpp':
        return ['-std=c++20', *out, '-ffp-contract=off', '-DAXIOM_OPAQUE_INPUT',
                f'-DEXTENT={n}', f'-DREPEATS={REPEATS}']
    family, safety = mode.split(':')
    if safety not in SAFETIES:
        raise ValueError(mode)
    if safety == 'unchecked':
        out += ['--unchecked']
    if family == 'direct':
        return out
    out += ['--via-ir', '--ir-cprop', '--ir-dse']
    if family == 'graph':
        return out
    if family not in (*PREVIOUS, 'clean', 'rse-clean'):
        raise ValueError(mode)
    out += ['--ir-slp', '--ir-unroll=' + ('none' if family == 'none' else
            'late-clean' if family in ('clean', 'rse-clean') else 'late')]
    if family.startswith('rse'):
        out += ['--ir-array-rse']
    return out


def order(round_id):
    cases = list(CASES)
    offset = (round_id + 1) % len(cases)
    cases = cases[offset:] + cases[:offset]
    if round_id % 2:
        cases.reverse()
    out = []
    for ordinal, case in enumerate(cases):
        offset = (round_id + 1 + ordinal*3) % len(MODES)
        modes = MODES[offset:] + MODES[:offset]
        if round_id % 2:
            modes = tuple(reversed(modes))
        out.extend((*case, mode) for mode in modes)
    return out


def fingerprints(tool, path, n, level, mode, binary, focus=False):
    opts = flags(n, level, mode)
    command = [tool, *opts, path] if mode == 'cpp' else [tool, path, *opts]
    ir = run([*command, '-S', '-emit-llvm', '-o', '-'] if mode == 'cpp'
             else [*command, '--emit-llvm'])
    asm = run([*command, '-S', '-o', '-'] if mode == 'cpp' else [*command, '--emit-asm'])
    if ir.stderr or asm.stderr or run([*command, '-o', binary]).stderr:
        raise ValueError('unexpected build diagnostic')
    # Retain raw focal IR and assembly, and the hash of every emitted file.
    row = dict(mode=mode, flags=opts, binary_sha256=digest(binary.read_bytes()),
               llvm_sha256=digest(ir.stdout), asm_sha256=digest(asm.stdout),
               counts=static_counts(ir.stdout.decode(), asm.stdout.decode()))
    if focus:
        row.update(llvm=ir.stdout.decode(), asm=asm.stdout.decode())
    return row


def verify_previous(compiler, baseline, folder, path, n, repeated, level, rows):
    by_mode = {row['mode']:row for row in rows}
    result = []
    for safety in SAFETIES:
        for family in PREVIOUS:
            mode = f'{family}:{safety}'
            new = by_mode.get(mode)
            if new is None:
                new = fingerprints(compiler, path, n, level, mode, folder/'new-control')
            old = fingerprints(baseline, path, n, level, mode, folder/'old-control')
            keys = ('binary_sha256', 'llvm_sha256', 'asm_sha256')
            if any(new[k] != old[k] for k in keys):
                raise ValueError(f'prior schedule changed: {n=} {repeated=} {level=} {mode}')
            result.append(dict(mode=mode, candidate={k:new[k] for k in keys},
                               baseline={k:old[k] for k in keys}))
    return result


def record(compiler, baseline, core, output):
    if output.exists() or revision(baseline.parents[2]) != BASELINE:
        raise ValueError('existing output or unverified baseline')
    partial = output.with_suffix('.partial.json.gz')
    if partial.exists():
        raise ValueError('existing partial output')
    run(['git','-C',baseline.parents[2],'diff','--exit-code','HEAD','--',
         'src','include','runtime','CMakeLists.txt','CMakePresets.json'])
    record = dict(schema=1, utc=datetime.now(timezone.utc).isoformat(),
                  baseline=BASELINE, candidate_base=revision(compiler.parents[2]),
                  compiler_sha256=digest(compiler.read_bytes()),
                  baseline_sha256=digest(baseline.read_bytes()),
                  compiler_runtime_sha256=digest((compiler.parent/'libaxiom_rt.a').read_bytes()),
                  baseline_runtime_sha256=digest((baseline.parent/'libaxiom_rt.a').read_bytes()),
                  sources={p:digest((ROOT/p).read_bytes()) for p in SOURCES},
                  host=machine(core), repeats=REPEATS, rounds=ROUNDS, warmups=1,
                  cases=[], observations=[])
    def checkpoint():
        partial.write_bytes(gzip.compress((json.dumps(record,separators=(',',':'))+'\n').encode(),mtime=0))
    with TemporaryDirectory(prefix='axiom-late-clean-bench-') as tmp:
        folder=Path(tmp)
        path, cpp, trap = folder/'case.ax', folder/'case.cpp', folder/'trap.ax'
        binaries={}
        for n, repeated, level in CASES:
            path.write_text(program(n,repeated))
            cpp.write_text(cpp_program(ROOT,n,repeated))
            trap.write_text(trap_program(n,repeated))
            row=dict(n=n,repeated=repeated,level=level,source_sha256=digest(path.read_bytes()),
                     cpp_source_sha256=digest(cpp.read_bytes()),trap_source_sha256=digest(trap.read_bytes()),
                     modes=[],traps=[])
            for mode in MODES:
                binary=folder/f'{n}-{int(repeated)}-{level}-{mode}'
                row['modes'].append(fingerprints('clang++-18' if mode=='cpp' else compiler,
                    cpp if mode=='cpp' else path,n,level,mode,binary,
                    focus=(n==32 and not repeated and level==2 and mode.endswith(':checked'))))
                binaries[n,repeated,level,mode]=binary
                if mode.endswith(':checked'):
                    opts=flags(n,level,mode)
                    bad=folder/'bad'
                    run([compiler,trap,*opts,'-o',bad])
                    got=observe(bad,core,None)
                    if got!=trap_expected(n):
                        raise ValueError(f'wrong checked trap {mode} {n}: {got}')
                    row['traps'].append(dict(mode=mode,binary_sha256=digest(bad.read_bytes()),**got))
            row['unchanged']=verify_previous(compiler,baseline,folder,path,n,repeated,level,row['modes'])
            record['cases'].append(row)
            checkpoint()
            print(f'PASS builds, previous schedules, traps: {n=} {repeated=} O{level}',flush=True)
        for r in range(-1,ROUNDS):
            for i,(n,repeated,level,mode) in enumerate(order(r)):
                record['observations'].append(dict(round=r,position=i,n=n,repeated=repeated,level=level,mode=mode,
                    **observe(binaries[n,repeated,level,mode],core,expected(n,REPEATS))))
            checkpoint()
            print(f'PASS round {r}: {len(binaries)} full outputs',flush=True)
    with output.open('xb') as f:f.write(partial.read_bytes())
    partial.unlink()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compiler',type=Path,required=True)
    p.add_argument('--baseline',type=Path,required=True)
    p.add_argument('--core',type=int,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    record(a.compiler.resolve(),a.baseline.resolve(),a.core,a.output.resolve())
