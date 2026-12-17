#!/usr/bin/env python3
"""Paired numerical runtime comparison of direct and graph lowering.

JSONL is emitted incrementally, with a provenance header and every warmup
and measured process. An incomplete run is intentionally not reportable.
"""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import tempfile
import time

from run_bench import specialized_source
from trials import SIZES

MODES = {
    'cpp': ['-std=c++20', '-O3', '-march=native'],
    'direct_checked': ['-O3', '-march=native'],
    'graph_checked': ['-O3', '-march=native', '--via-ir'],
    'graph_both_checked': ['-O3', '-march=native', '--via-ir', '--ir-cprop', '--ir-dse'],
    'direct_unchecked': ['-O3', '-march=native', '--unchecked'],
    'graph_unchecked': ['-O3', '-march=native', '--unchecked', '--via-ir'],
    'graph_both_unchecked': ['-O3', '-march=native', '--unchecked', '--via-ir',
                             '--ir-cprop', '--ir-dse'],
}
SAMPLES = 7
ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def emit(data):
    print(json.dumps(data, separators=(',', ':')), flush=True)


def trial(command):
    start = time.perf_counter_ns()
    outcome = subprocess.run(command, check=True, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True, timeout=180)
    wall = time.perf_counter_ns() - start
    if outcome.stderr or len(outcome.stdout.splitlines()) != 2:
        raise ValueError(f'unexpected output from {command}: {outcome!r}')
    checksum, seconds = map(float, outcome.stdout.splitlines())
    if not math.isfinite(checksum) or not math.isfinite(seconds) or not 0 < seconds <= wall / 1e9:
        raise ValueError(f'invalid timing from {command}')
    return checksum, seconds, wall


def measure(compiler, core):
    os.chdir(ROOT)
    if core not in os.sched_getaffinity(0):
        raise ValueError('requested CPU is not allowed')
    os.sched_setaffinity(0, {core})
    info = dict(row.split(':', 1) for row in Path('/proc/cpuinfo').read_text().split('\n\n')[0].splitlines()
                if ':' in row)
    info = {k.strip(): v.strip() for k, v in info.items()}
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--', 'src', 'include', 'runtime',
                    'CMakeLists.txt', 'bench/kernels', 'bench/cpp/reference.cpp'], check=True)
    # The caller must build the exact recorded revision before measuring.
    emit(dict(schema=1, kind='header', revision=revision,
              compiler_sha256=digest(compiler), cpp_source_sha256=digest(Path('bench/cpp/reference.cpp')),
              compiler_version=subprocess.check_output([compiler, '--version'], text=True).strip(),
              cxx_version=subprocess.check_output(['clang++-18', '--version'], text=True).splitlines()[0],
              host=dict(cpu=info['model name'], flags=info['flags'].split(), os=platform.platform(),
                        core=core, ram=Path('/proc/meminfo').read_text().splitlines()[0]),
              samples=SAMPLES, flags=MODES, utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())))
    with tempfile.TemporaryDirectory(prefix='axiom-graph-bench-') as tmp:
        work = Path(tmp)
        cpp = work / 'cpp'
        subprocess.run(['clang++-18', *MODES['cpp'], 'bench/cpp/reference.cpp', '-o', cpp],
                       check=True, timeout=180)
        modes = list(MODES)
        for kernel, sizes in SIZES.items():
            for n in sizes:
                source = work / f'{kernel}-{n}.ax'
                source.write_text(specialized_source(kernel, n))
                binaries = {'cpp': cpp}
                for mode in modes[1:]:
                    binary = work / mode
                    subprocess.run([compiler, source, *MODES[mode], '-o', binary],
                                   check=True, timeout=180)
                    binaries[mode] = binary
                checksums = {}
                expected = None
                # One warmup per mode, then rotate order across paired rounds.
                # A seven-mode/seven-round rotation balances each position.
                for round_no in range(-1, SAMPLES):
                    rotation = max(round_no, 0)
                    order = modes[rotation:] + modes[:rotation]
                    for position, mode in enumerate(order):
                        command = [cpp, kernel, str(n)] if mode == 'cpp' else [binaries[mode]]
                        checksum, seconds, wall = trial(command)
                        if mode in checksums and checksum != checksums[mode]:
                            raise ValueError(f'nondeterministic checksum: {kernel}/{n}/{mode}')
                        checksums[mode] = checksum
                        if mode == 'cpp':
                            expected = checksum
                        if expected is None or not math.isclose(checksum, expected, rel_tol=1e-9):
                            raise ValueError(f'wrong numerical result: {kernel}/{n}/{mode}')
                        emit(dict(kind='sample', kernel=kernel, n=n, mode=mode, round=round_no,
                                  position=position, input_sha256=digest(source),
                                  binary_sha256=digest(binaries[mode]), checksum=checksum,
                                  kernel_seconds=seconds, wall_ns=wall))
                for binary in binaries.values():
                    if binary != cpp:
                        binary.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler', type=Path, default=ROOT / 'build/release/axc')
    parser.add_argument('--core', type=int, default=min(os.sched_getaffinity(0)))
    args = parser.parse_args()
    measure(args.compiler.resolve(), args.core)


if __name__ == '__main__':
    main()
