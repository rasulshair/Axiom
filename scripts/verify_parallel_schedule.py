#!/usr/bin/env python3
"""Run the composed binary64 callbacks with TSan and observed setup fallback."""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from parallel_float_edges import cases
from verify_compiled_parallel import callback, FLAGS as TSAN_FLAGS

NAMES = ('independent-arithmetic-31', 'independent-arithmetic-33')
FLAGS = ['--via-ir', '--parallel-workers', '32', '-O3', '--ir-slp', '--ir-unroll=late']
RUNTIME = ('runtime/axiom_rt.c', 'runtime/axiom_parallel.c')
WRAPPER = 'tests/parallel_schedule_fallback.c'
SOURCES = (*RUNTIME, 'runtime/axiom_parallel.h', WRAPPER, 'tests/parallel_float_edges.py',
           'scripts/verify_compiled_parallel.py', 'scripts/verify_parallel_schedule.py')
LINK_FLAGS = ['-pthread', '-lm', '-Wl,--wrap=pthread_create', '-Wl,--wrap=pthread_join']
SETTINGS = {'TSAN_OPTIONS': 'halt_on_error=1'}
MODES = {
    'normal': 'axiom-test-team attempts=31 created=31 joined=31 injected=0\n',
    'fail-second': 'axiom-test-team attempts=2 created=1 joined=1 injected=1\n',
}


def digest(value):
    return hashlib.sha256(value.encode() if isinstance(value, str) else value).hexdigest()


def selected_cases():
    return {name: (source, expected) for name, source, expected, eligible in cases()
            if eligible and name in NAMES}


def mark(ir):
    calls = [line for line in ir.splitlines()
             if 'call ' in line and '@ax_team_run(' in line]
    if len(calls) != 1 or '@ax.parallel.k.' not in calls[0]:
        raise ValueError('missing compiled team dispatch')
    marked, count = re.subn(r'(?m)^(define [^\n]*?) \{$', r'\1 sanitize_thread {', ir)
    if not count or count != sum(line.startswith('define ') for line in ir.splitlines()):
        raise ValueError('not all emitted definitions instrumentable')
    return marked


def checked(args):
    result = subprocess.run(args, cwd=ROOT, capture_output=True, timeout=120, check=True)
    if result.stderr:
        raise RuntimeError(result.stderr.decode(errors='replace'))
    return result.stdout


def verify(compiler, out):
    # Avoid replacing a previous record; failures remain visible on stderr.
    if out.exists():
        raise FileExistsError(out)
    revision = checked(['git', 'rev-parse', 'HEAD']).decode().strip()
    tree = checked(['git', 'rev-parse', 'HEAD^{tree}']).decode().strip()
    checked(['git', 'diff', '--exit-code', 'HEAD', '--', 'src', 'include', 'runtime', 'CMakeLists.txt'])
    record = dict(schema=1, utc=datetime.now(timezone.utc).isoformat(),
                  compiler_base_revision=revision, compiler_base_tree=tree,
                  compiler_sha256=digest(compiler.read_bytes()),
                  compiler_version=checked([compiler, '--version']).decode().strip(),
                  clang=checked(['clang-18', '--version']).decode().splitlines()[0],
                  flags=FLAGS, tsan_flags=TSAN_FLAGS, link_flags=LINK_FLAGS, settings=SETTINGS,
                  source_hashes={path: digest((ROOT/path).read_bytes()) for path in SOURCES},
                  cases=[])
    with tempfile.TemporaryDirectory(prefix='axiom-schedule-race-') as directory:
        work = Path(directory)
        for name, (source, expected) in selected_cases().items():
            src = work/(name+'.ax')
            src.write_text(source)
            direct = work/(name+'-direct')
            checked([compiler, src, '-O3', '-o', direct])
            direct_run = subprocess.run([direct], capture_output=True, timeout=40, text=True)
            if (direct_run.returncode, direct_run.stdout, direct_run.stderr) != (0, expected, ''):
                raise RuntimeError(f'{name}: direct baseline did not match the oracle: {direct_run}')
            reference = dict(flags=['-O3'], returncode=direct_run.returncode, stdout=direct_run.stdout,
                             stdout_sha256=digest(direct_run.stdout), stderr=direct_run.stderr,
                             binary_sha256=digest(direct.read_bytes()))
            raw = checked([compiler, src, *FLAGS, '--emit-llvm']).decode()
            marked = mark(raw)
            ir = work/(name+'.ll')
            ir.write_text(marked)
            instrumented = work/(name+'-instrumented.ll')
            checked(['clang-18', '-S', '-emit-llvm', *TSAN_FLAGS, ir, '-o', instrumented])
            instrumented_ir = instrumented.read_text()
            callback(instrumented_ir)
            exe = work/name
            checked(['clang-18', *TSAN_FLAGS, ir, *RUNTIME, WRAPPER, *LINK_FLAGS, '-o', exe])
            row = dict(name=name, source_sha256=digest(source), raw_ir=raw, raw_ir_sha256=digest(raw),
                       marked_ir_sha256=digest(marked), instrumented_ir=instrumented_ir,
                       instrumented_ir_sha256=digest(instrumented_ir),
                       binary_sha256=digest(exe.read_bytes()), reference=reference, runs=[])
            for mode, marker in MODES.items():
                result = subprocess.run([exe], env=dict(os.environ, **SETTINGS, AXIOM_TEST_SETUP=mode),
                                        capture_output=True, timeout=40, text=True)
                if (result.returncode, result.stdout, result.stderr) != (0, expected, marker):
                    raise RuntimeError(f'{name}/{mode}: exit={result.returncode}\n'
                                       f'stdout={result.stdout!r}\nstderr={result.stderr!r}')
                row['runs'].append(dict(mode=mode, returncode=result.returncode, stdout=result.stdout,
                                        stdout_sha256=digest(result.stdout), stderr=result.stderr))
                print(f'PASS {name}/{mode}: {marker.strip()}', flush=True)
            record['cases'].append(row)
    from parallel_schedule_evidence import validate
    validate(record)
    with out.open('xb') as stream:
        stream.write(gzip.compress((json.dumps(record, indent=2)+'\n').encode(), mtime=0))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    verify(args.compiler.resolve(), args.output.resolve())
