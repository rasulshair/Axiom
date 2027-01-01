#!/usr/bin/env python3
"""Matched checked/unchecked short-width SAXPY at O2 and O3."""
import argparse
from datetime import datetime, timezone
import gzip
import json
import os
import platform
from pathlib import Path
import subprocess
import tempfile
import time

from boundary_bench import ACCEPTED, THREADS, digest, parse_output, revision
from saxpy_padding_study import static_counts
from saxpy_runtime_control import source as runtime_source, expected as runtime_expected
from saxpy_store_study import artifact

ROOT = Path(__file__).resolve().parents[1]
REPEATS = 1048576
ROUNDS = 10
CPP = 'bench/cpp/saxpy_runtime_control.cpp'
CASES = tuple((n, repeated, level) for n in (31, 32, 33)
              for repeated in (False, True) for level in (2, 3))
FAMILIES = ('accepted', 'direct', 'graph', 'composed', 'rse')
MODES = ('cpp',) + tuple(f'{kind}-{safety}' for safety in ('checked', 'unchecked')
                        for kind in FAMILIES)
CHECKED = tuple(f'{kind}-checked' for kind in FAMILIES)
SOURCES = ('bench/saxpy_checked_composition.py', 'bench/saxpy_runtime_control.py',
           'bench/saxpy_padding_study.py', 'bench/saxpy_store_study.py',
           'bench/boundary_bench.py', 'bench/matvec_bench.py', CPP)


def program(n, repeated):
    raw = runtime_source(n, REPEATS, 'runtime')
    if repeated:
        anchor = '    let start = clock();'
        assert raw.count(anchor) == 1
        raw = raw.replace(anchor, f'    b[{n-1}] = {((n-1)%5)-2}.0;\n' + anchor)
    return raw


def cpp_program(root, n, repeated):
    raw = (root/CPP).read_text()
    if repeated:
        anchor = '  auto start = std::chrono::steady_clock::now();'
        assert raw.count(anchor) == 1
        raw = raw.replace(anchor, f'  b[{n-1}] = {((n-1)%5)-2}.0;\n' + anchor)
    return raw


def trap_program(n, repeated):
    # The only changed kernel operation is its upper bound. Print before
    # invoking it; the invalid access must trap before any timing/result.
    raw = program(n, repeated)
    before = f'for i in 0..{n} {{ b[i] ='
    assert raw.count(before) == 1
    return raw.replace(before, f'for i in 0..{n+1} {{ b[i] =').replace(
        '    let start = clock();', '    print(42);\n    let start = clock();')


def trap_expected(n):
    line = trap_program(n, False).splitlines()[1]
    column = line.index('b[i]') + 3
    return dict(returncode=2, stdout='42\n',
                stderr=f'axiom:2:{column}: index {n} outside [0, {n})\n')


def flags(n, level, mode):
    out = [f'-O{level}', '-march=native']
    if mode == 'cpp':
        return ['-std=c++20', *out, '-ffp-contract=off', '-DAXIOM_OPAQUE_INPUT',
                f'-DEXTENT={n}', f'-DREPEATS={REPEATS}']
    family, safety = mode.split('-')
    if family not in FAMILIES or safety not in ('checked', 'unchecked'):
        raise ValueError('unknown mode')
    if safety == 'unchecked':
        out += ['--unchecked']
    if family in ('graph', 'composed', 'rse'):
        out += ['--via-ir', '--ir-cprop', '--ir-dse']
    if family in ('composed', 'rse'):
        out += ['--ir-slp', '--ir-unroll=late']
    if family == 'rse':
        out += ['--ir-array-rse']
    return out


def order(round_id):
    # Interleave levels, source controls and all mode samples. Rotation
    # prevents any one mode from always starting/ending a cohort.
    cases = list(CASES)
    offset = (round_id+1) % len(cases)
    cases = cases[offset:] + cases[:offset]
    if round_id % 2:
        cases.reverse()
    out = []
    for ordinal, case in enumerate(cases):
        offset = (round_id+1+ordinal*3) % len(MODES)
        modes = MODES[offset:] + MODES[:offset]
        if round_id % 2:
            modes = tuple(reversed(modes))
        out.extend((*case, mode) for mode in modes)
    return out


def run(command):
    return subprocess.run(command, check=True, capture_output=True, timeout=120)


def observe(binary, core, oracle):
    start = time.perf_counter_ns()
    p = subprocess.run(['taskset', '-c', str(core), str(binary)],
                       env=dict(os.environ, **THREADS), capture_output=True, timeout=120)
    wall = time.perf_counter_ns() - start
    row = dict(returncode=p.returncode, stdout=p.stdout.decode('ascii'),
               stderr=p.stderr.decode('ascii'))
    if oracle is None:  # Only invoked for checked trap controls.
        return row
    if p.returncode or p.stderr:
        raise ValueError(f'failed numerical execution: {row}')
    return dict(**row, wall_ns=wall, kernel_seconds=parse_output(p.stdout, oracle))


def machine(core):
    # This native-only study does not invoke NumPy or Hyperfine. Record
    # the actual tools used rather than requiring unrelated dependencies.
    cpu = dict(line.split(':',1) for line in
               Path('/proc/cpuinfo').read_text().split('\n\n')[0].splitlines() if ':' in line)
    cpu = {k.strip():v.strip() for k,v in cpu.items()}
    mem = Path('/proc/meminfo').read_text().splitlines()
    return dict(cpu=cpu['model name'], processor_flags=sorted(cpu.get('flags','').split()),
                core=core, allowed_cpus=sorted(os.sched_getaffinity(0)), logical_cpus=os.cpu_count(),
                os=platform.platform(), python=platform.python_version(), threads=THREADS,
                visible_mem_kib=next(int(x.split()[1]) for x in mem if x.startswith('MemTotal:')),
                clang=subprocess.check_output(['clang++-18','--version'],text=True).strip(),
                llvm=subprocess.check_output(['llvm-config-18','--version'],text=True).strip())


def record(compiler, reference, core, output):
    partial = output.with_suffix('.partial.json.gz')
    if output.exists() or partial.exists() or core not in os.sched_getaffinity(0):
        raise ValueError('existing output or unavailable CPU')
    if revision(reference.parents[2]) != ACCEPTED:
        raise ValueError('unverified accepted compiler revision')
    # Benchmark scripts may be uncommitted while measuring; the compiler
    # sources themselves must match their stated revisions.
    for checkout in (reference.parents[2], compiler.parents[2]):
        subprocess.run(['git','-C',checkout,'diff','--exit-code','HEAD','--',
                        'src','include','runtime','CMakeLists.txt','CMakePresets.json'],
                       check=True, capture_output=True)
    data = dict(schema=1, utc=datetime.now(timezone.utc).isoformat(),
                revision=revision(ROOT), compiler_revision=revision(compiler.parents[2]),
                accepted=ACCEPTED, compiler_sha256=digest(compiler.read_bytes()),
                reference_sha256=digest(reference.read_bytes()),
                runtime_sha256=digest((compiler.parent/'libaxiom_rt.a').read_bytes()),
                reference_runtime_sha256=digest((reference.parent/'libaxiom_rt.a').read_bytes()),
                sources={p:digest((ROOT/p).read_bytes()) for p in SOURCES},
                host=machine(core), repeats=REPEATS, rounds=ROUNDS, warmups=1,
                cases=[], observations=[])

    def save_partial():
        partial.write_bytes(gzip.compress((json.dumps(data,separators=(',',':'))+'\n').encode(),mtime=0))

    with tempfile.TemporaryDirectory(prefix='axiom-checked-saxpy-') as tmp:
        folder = Path(tmp)
        binaries = {}
        for n, repeated, level in CASES:
            path = folder/'case.ax'
            cpp = folder/'case.cpp'
            trap = folder/'trap.ax'
            path.write_text(program(n, repeated))
            cpp.write_text(cpp_program(ROOT, n, repeated))
            trap.write_text(trap_program(n, repeated))
            row = dict(n=n, repeated=repeated, level=level,
                       source_sha256=digest(path.read_bytes()), cpp_source_sha256=digest(cpp.read_bytes()),
                       trap_source_sha256=digest(trap.read_bytes()), modes=[], traps=[])
            for mode in MODES:
                opts = flags(n, level, mode)
                binary = folder/f'{n}-{int(repeated)}-{level}-{mode}'
                if mode == 'cpp':
                    command = ['clang++-18', *opts, cpp]
                    ir = run([*command, '-S', '-emit-llvm', '-o', '-'])
                    asm = run([*command, '-S', '-o', '-'])
                else:
                    tool = reference if mode.startswith('accepted-') else compiler
                    command = [tool, path, *opts]
                    ir = run([*command, '--emit-llvm'])
                    asm = run([*command, '--emit-asm'])
                if ir.stderr or asm.stderr or run([*command, '-o', binary]).stderr:
                    raise ValueError('unexpected build diagnostic')
                binaries[n,repeated,level,mode] = binary
                row['modes'].append(dict(mode=mode, flags=opts,
                    binary_sha256=digest(binary.read_bytes()), llvm=artifact(ir.stdout),
                    asm=artifact(asm.stdout),
                    counts=static_counts(ir.stdout.decode(), asm.stdout.decode())))
                if mode in CHECKED:
                    bad = folder/'bad'
                    run([tool, trap, *opts, '-o', bad])
                    result = observe(bad, core, None)
                    if result != trap_expected(n):
                        raise ValueError(f'wrong checked trap {mode} {n}: {result}')
                    row['traps'].append(dict(mode=mode, binary_sha256=digest(bad.read_bytes()), **result))
            data['cases'].append(row)
            save_partial()
            print(f'PASS builds and checked traps: {n=} {repeated=} O{level}', flush=True)
        for r in range(-1, ROUNDS):
            for i, (n, repeated, level, mode) in enumerate(order(r)):
                data['observations'].append(dict(round=r, position=i, n=n, repeated=repeated,
                    level=level, mode=mode,
                    **observe(binaries[n,repeated,level,mode],core,runtime_expected(n,REPEATS))))
            save_partial()
            print(f'PASS round {r}: {len(binaries)} full outputs', flush=True)
    with output.open('xb') as f:
        f.write(partial.read_bytes())
    partial.unlink()


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compiler', type=Path, required=True)
    p.add_argument('--reference', type=Path, required=True)
    p.add_argument('--core', type=int, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    record(a.compiler.resolve(), a.reference.resolve(), a.core, a.output.resolve())
