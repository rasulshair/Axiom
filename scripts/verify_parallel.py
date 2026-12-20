#!/usr/bin/env python3
"""Run independent bounded-runtime tests and retain distinct race/coverage evidence."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ['runtime/axiom_parallel.c', 'runtime/axiom_parallel.h', 'tests/parallel_runtime.c']
WRAPS = ['pthread_create', 'pthread_join', 'calloc', 'pthread_mutex_init',
         'pthread_mutex_destroy', 'pthread_cond_init', 'pthread_cond_destroy']
BASE = ['-std=c11', '-Wall', '-Wextra', '-Werror', '-pthread', '-I', 'runtime']
TEST_FILES = ['runtime/axiom_parallel.c', 'tests/parallel_runtime.c']
MODES = {
    'asan': ('clang-18', ['-g', '-O1', '-fsanitize=address,undefined', '-fno-sanitize-recover=all']),
    'gcc': ('gcc-13', ['-O2', '-DNDEBUG']),
    'tsan': ('clang-18', ['-g', '-O1', '-fsanitize=thread']),
    'coverage': ('clang-18', ['-g', '-O0', '-fprofile-instr-generate', '-fcoverage-mapping']),
}
ENV = {'asan': {'ASAN_OPTIONS': 'detect_leaks=0:halt_on_error=1', 'UBSAN_OPTIONS': 'halt_on_error=1'},
       'tsan': {'TSAN_OPTIONS': 'halt_on_error=1'}}


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def run(args, log, env=None):
    result = subprocess.run(args, env=env, capture_output=True, timeout=120)
    log.write_bytes(result.stdout+result.stderr)
    if result.returncode:
        raise RuntimeError(f'{args[0]} returned {result.returncode}; see {log}')
    return result.stdout


def verify():
    os.chdir(ROOT)
    Path('build').mkdir(exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='parallel-check-', dir='build'))
    records = {}
    for mode, (compiler, flags) in MODES.items():
        binary = work / mode
        command = [compiler, *BASE, *flags, *TEST_FILES,
                   '-Wl,'+','.join('--wrap='+name for name in WRAPS), '-o', str(binary)]
        run(command, work / f'{mode}-build.log')
        env = dict(os.environ, **ENV.get(mode, {}))
        if mode == 'coverage':
            env['LLVM_PROFILE_FILE'] = str(work / 'runtime.profraw')
        log = work / f'{mode}.log'
        run([str(binary)], log, env)
        records[mode] = dict(compiler=subprocess.check_output([compiler, '--version'], text=True).splitlines()[0],
                             flags=BASE+flags, returncode=0, settings=ENV.get(mode, {}),
                             build_log_sha256=digest(work / f'{mode}-build.log'), log_sha256=digest(log))
    profile = work/'runtime.profdata'
    run(['llvm-profdata-18', 'merge', '-sparse', str(work/'runtime.profraw'), '-o', str(profile)], work/'profile.log')
    args = [str(work/'coverage'), '-instr-profile='+str(profile), '-sources', 'runtime/axiom_parallel.c']
    run(['llvm-cov-18', 'report', *args], work/'coverage.txt')
    summary = json.loads(run(['llvm-cov-18', 'export', '-summary-only', *args], work/'coverage-export.log'))
    files = summary['data'][0]['files']
    if len(files) != 1 or Path(files[0]['filename']).name != 'axiom_parallel.c':
        raise ValueError('unexpected bounded-runtime coverage scope')
    files[0]['filename'] = 'runtime/axiom_parallel.c'
    (work/'coverage.json').write_text(json.dumps(summary, indent=2)+'\n')
    # Only promote a complete set of successfully executed modes.
    out = Path('metrics/verification')
    for mode in MODES:
        shutil.copyfile(work/f'{mode}.log', out/f'parallel-{mode}.log')
        shutil.copyfile(work/f'{mode}-build.log', out/f'parallel-{mode}-build.log')
    for name in ('coverage.json', 'coverage.txt'):
        shutil.copyfile(work/name, out/('parallel-'+name))
    record = dict(schema=1, utc=datetime.now(timezone.utc).isoformat(),
                  source_hashes={p:digest(p) for p in [*SOURCES, 'scripts/verify_parallel.py']},
                  wrappers=WRAPS, modes=records, coverage_sha256=digest(out/'parallel-coverage.json'),
                  coverage_text_sha256=digest(out/'parallel-coverage.txt'))
    (out/'parallel-runtime.json').write_text(json.dumps(record,indent=2)+'\n')
    print(json.dumps(summary['data'][0]['totals'],indent=2))
    print('Four standalone configurations passed; raw logs in metrics/verification.')


if __name__ == '__main__':
    verify()
