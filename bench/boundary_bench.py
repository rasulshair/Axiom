#!/usr/bin/env python3
"""Record matched repeated SAXPY around vector tails and storage boundaries."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
CASES = tuple((n, repeats) for middle, repeats in (
    (8, 8192), (32, 2048), (2048, 128), (8192, 32), (32768, 8))
    for n in (middle - 1, middle, middle + 1))
ROUNDS = 7
CPP = 'bench/cpp/boundary_saxpy.cpp'
PYTHON = 'bench/python/boundary_saxpy.py'
MODES = {
    'cpp': ['-std=c++20', '-O3', '-march=native', '-ffp-contract=off'],
    'direct-checked': ['-O3', '-march=native'],
    'direct-unchecked': ['-O3', '-march=native', '--unchecked'],
    'graph-unchecked': ['-O3', '-march=native', '--unchecked', '--via-ir', '--ir-cprop', '--ir-dse'],
    'python': [],
    'numpy': [],
}
THREADS = {v: '1' for v in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS',
                            'MKL_NUM_THREADS', 'BLIS_NUM_THREADS')}
ACCEPTED = 'd0daefdde1502682b19a494c4e697a227745a6b8'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def source(n, repeats):
    return f'''fn kernel(a: [f64; {n}], b: mut [f64; {n}]) {{
    for i in 0..{n} {{ b[i] = 3.0*a[i] + b[i]; }}
}}
fn main() -> i64 {{
    let mut a: [f64; {n}];
    let mut b: [f64; {n}];
    for i in 0..{n} {{
        a[i] = (i%7-3) as f64;
        b[i] = (i%5-2) as f64;
    }}
    let start = clock();
    for rep in 0..{repeats} {{ kernel(a,b); }}
    let elapsed = clock()-start;
    print(elapsed);
    for i in 0..{n} {{ print(b[i]); }}
    return 0;
}}
'''


def expected(n, repeats):
    # Closed-form integer oracle, independent of all four implementations.
    return ''.join(f'{i%5-2 + repeats*3*(i%7-3)}\n' for i in range(n)).encode()


def parse_output(stdout, oracle):
    elapsed, sep, output = stdout.partition(b'\n')
    if not sep or output != oracle:
        raise ValueError('full output does not match independent oracle')
    try:
        value = float(elapsed)
    except ValueError:
        raise ValueError('invalid timing') from None
    if not (math.isfinite(value) and value > 0):
        raise ValueError('invalid timing')
    return elapsed.decode('ascii')


def revision(path):
    return subprocess.check_output(['git', '-C', path, 'rev-parse', 'HEAD'], text=True).strip()


def version(command):
    return subprocess.check_output(command, text=True).splitlines()[0]


def host(core):
    import numpy
    cpu = dict(line.split(':', 1) for line in Path('/proc/cpuinfo').read_text().split('\n\n')[0].splitlines() if ':' in line)
    cpu = {key.strip(): value.strip() for key, value in cpu.items()}
    return dict(cpu=cpu['model name'], simd=sorted(flag for flag in cpu.get('flags', '').split() if flag.startswith('avx')),
                core=core, os=platform.platform(), python=platform.python_version(),
                numpy=numpy.__version__, clang=version(['clang++-18', '--version']),
                threads=THREADS)


def sample(cmd, oracle, core):
    before = time.perf_counter_ns()
    run = subprocess.run(['taskset', '-c', str(core), *map(str, cmd)],
                         env=dict(os.environ, **THREADS), capture_output=True, timeout=120)
    wall = time.perf_counter_ns() - before
    if run.returncode or run.stderr:
        raise ValueError(f'unsuccessful process: {run.returncode}, {run.stderr[:200]!r}')
    kernel = parse_output(run.stdout, oracle)
    return dict(returncode=run.returncode, stderr_sha256=digest(run.stderr),
                stdout_sha256=digest(run.stdout), output_sha256=digest(oracle),
                kernel_seconds=kernel, wall_ns=wall)


def record(compiler, reference, core, output):
    if core not in os.sched_getaffinity(0):
        raise ValueError('CPU is unavailable')
    if revision(reference.parents[2]) != ACCEPTED:
        raise ValueError('reference must be built from the accepted revision')
    if output.exists():
        raise FileExistsError(output)
    record = dict(schema=1, utc=datetime.now(timezone.utc).isoformat(), revision=revision(ROOT),
                  accepted=ACCEPTED, compiler_sha256=digest(compiler.read_bytes()),
                  reference_sha256=digest(reference.read_bytes()),
                  cpp_sha256=digest((ROOT/CPP).read_bytes()),
                  python_sha256=digest((ROOT/PYTHON).read_bytes()),
                  runner_sha256=digest(Path(__file__).read_bytes()), host=host(core),
                  modes=MODES, rounds=ROUNDS, warmups=1, cases=[])
    with tempfile.TemporaryDirectory(prefix='axiom-boundary-') as tmp:
        folder = Path(tmp)
        for ordinal, (n, repeats) in enumerate(CASES):
            ax = folder / 'case.ax'
            ax.write_text(source(n, repeats))
            oracle = expected(n, repeats)
            commands, binaries = {}, {}
            for mode, flags in MODES.items():
                binary = folder / mode
                if mode == 'cpp':
                    subprocess.run(['clang++-18', *flags, f'-DEXTENT={n}', f'-DREPEATS={repeats}',
                                    ROOT/CPP, '-o', binary], check=True)
                elif mode in ('python', 'numpy'):
                    commands[mode] = [sys.executable, ROOT/PYTHON, mode, n, repeats]
                    continue
                else:
                    subprocess.run([compiler, ax, *flags, '-o', binary], check=True)
                commands[mode] = [binary]
                binaries[mode] = digest(binary.read_bytes())
            ref_binary = folder / 'accepted'
            subprocess.run([reference, ax, *MODES['direct-unchecked'], '-o', ref_binary], check=True)
            ref = sample([ref_binary], oracle, core)
            ref['binary_sha256'] = digest(ref_binary.read_bytes())
            samples = []
            modes = list(MODES)
            for round_id in range(-1, ROUNDS):
                offset = (ordinal + round_id + 1) % len(modes)
                for position, mode in enumerate(modes[offset:] + modes[:offset]):
                    row = sample(commands[mode], oracle, core)
                    row.update(mode=mode, round=round_id, position=position)
                    samples.append(row)
            record['cases'].append(dict(n=n, repeats=repeats, source_sha256=digest(ax.read_bytes()),
                                        expected_sha256=digest(oracle), binaries=binaries,
                                        reference=ref, samples=samples))
            print(f'PASS n={n} repeats={repeats}, {len(samples)} full outputs + accepted', flush=True)
            # Durable in scratch even if a later case is interrupted. Publication
            # requires the complete inventory and replay validation.
            partial = output.with_suffix('.partial.json')
            partial.write_text(json.dumps(record, separators=(',', ':'))+'\n')
    with output.open('x') as stream:
        json.dump(record, stream, separators=(',', ':'))
        stream.write('\n')
    partial.unlink()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    emit = sub.add_parser('source')
    emit.add_argument('n', type=int)
    emit.add_argument('repeats', type=int)
    run = sub.add_parser('record')
    run.add_argument('--compiler', type=Path, required=True)
    run.add_argument('--reference', type=Path, required=True)
    run.add_argument('--core', type=int, default=min(os.sched_getaffinity(0)))
    run.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'source':
        if args.n < 1 or args.repeats < 1:
            parser.error('extent and repeats must be positive')
        print(source(args.n, args.repeats), end='')
    else:
        record(args.compiler.resolve(), args.reference.resolve(), args.core, args.output.resolve())
