#!/usr/bin/env python3
"""Paired comparison of two graph compilers on identical numerical kernels."""
import argparse
import os
import math
from pathlib import Path
import platform
import subprocess
import tempfile
import time

from compare_graph_runtime import ROOT, digest, emit, trial
from run_bench import specialized_source
from trials import SIZES

FLAGS = ['-O3', '-march=native', '--via-ir', '--ir-cprop', '--ir-dse']
MODES = {
    'cpp': ['-std=c++20', '-O3', '-march=native'],
    'before_checked': FLAGS,
    'after_checked': FLAGS,
    'before_unchecked': FLAGS + ['--unchecked'],
    'after_unchecked': FLAGS + ['--unchecked'],
}
SAMPLES = 5


def sources(root):
    paths = sorted(list((root / 'src').rglob('*.cpp')) +
                   list((root / 'include').rglob('*.hpp')) +
                   list((root / 'runtime').glob('*.c')) + [root / 'CMakeLists.txt'])
    return {str(path.relative_to(root)): digest(path) for path in paths}


def measure(before, after, before_source, core):
    os.chdir(ROOT)
    os.sched_setaffinity(0, {core})
    info = dict(row.split(':', 1) for row in Path('/proc/cpuinfo').read_text().split('\n\n')[0].splitlines()
                if ':' in row)
    info = {k.strip(): v.strip() for k, v in info.items()}
    before_files, after_files = sources(before_source), sources(ROOT)
    expected_difference = 'src/irgen/lower.cpp'
    if before_files.keys() != after_files.keys() or {k for k in before_files if before_files[k] != after_files[k]} != {expected_difference}:
        raise ValueError('expected exactly the alias-lowering source change')
    emit(dict(schema=1, kind='alias_header', before_sha256=digest(before), after_sha256=digest(after),
              before_sources=before_files, after_sources=after_files,
              cpp_source_sha256=digest(Path('bench/cpp/reference.cpp')),
              compiler_version=subprocess.check_output([after, '--version'], text=True).strip(),
              cxx_version=subprocess.check_output(['clang++-18', '--version'], text=True).splitlines()[0],
              host=dict(cpu=info['model name'], flags=info['flags'].split(), os=platform.platform(),
                        core=core, ram=Path('/proc/meminfo').read_text().splitlines()[0]),
              samples=SAMPLES, flags=MODES, utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())))
    with tempfile.TemporaryDirectory(prefix='axiom-alias-bench-') as tmp:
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
                    compiler = before if mode.startswith('before') else after
                    subprocess.run([compiler, source, *MODES[mode], '-o', binary],
                                   check=True, timeout=180)
                    binaries[mode] = binary
                checksums = {}
                expected = None
                for round_no in range(-1, SAMPLES):
                    rotation = max(round_no, 0)
                    for position, mode in enumerate(modes[rotation:] + modes[:rotation]):
                        command = [cpp, kernel, str(n)] if mode == 'cpp' else [binaries[mode]]
                        checksum, seconds, wall = trial(command)
                        if mode in checksums and checksums[mode] != checksum:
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


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before', type=Path)
    parser.add_argument('after', type=Path)
    parser.add_argument('--before-source', type=Path, required=True)
    parser.add_argument('--core', type=int, default=min(os.sched_getaffinity(0)))
    args = parser.parse_args()
    measure(args.before.resolve(), args.after.resolve(), args.before_source.resolve(), args.core)
