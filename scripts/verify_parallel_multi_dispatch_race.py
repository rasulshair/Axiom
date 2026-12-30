#!/usr/bin/env python3
"""Instrument successive compiled callbacks and observe actual team reuse and fallback."""
import argparse
from datetime import datetime, timezone
import gzip
import json
import os
import re
from pathlib import Path
import subprocess
import tempfile

from verify_parallel_composed_race import (
    ROOT, FLAGS, checked, digest, TSAN_FLAGS, LINK_FLAGS as BASE_LINK_FLAGS,
    SETTINGS, MODES, RUNTIME, WRAPPER, FINGERPRINTS as COMPOSED_SOURCES,
)
from parallel_multi_dispatch import CASES, program, inspect_ir

DISPATCH_WRAPPER = 'tests/parallel_multi_dispatch_wrapper.c'
LINK_FLAGS = [*BASE_LINK_FLAGS, '-Wl,--wrap=ax_team_run']
FINGERPRINTS = (*COMPOSED_SOURCES, 'tests/parallel_multi_dispatch.py',
                DISPATCH_WRAPPER, 'scripts/verify_parallel_multi_dispatch_race.py')


def eligible_cases():
    return {f'{kind}-{n}': (kind,n,*program(kind,n)[:2])
            for kind,n in CASES if kind != 'trap'}


def mark(raw):
    inspect_ir(raw, True, False)
    marked, count = re.subn(r'(?m)^(define [^\n]*?) \{$', r'\1 sanitize_thread {', raw)
    if not count or count != sum(line.startswith('define ') for line in raw.splitlines()):
        raise ValueError('not all emitted definitions instrumentable')
    return marked


def callback(inst):
    bodies = re.findall(r'^define [^\n]*@ax\.parallel\.([^.(]+)\.[^\n]*\n(.*?)^}', inst, re.M|re.S)
    if sorted(name for name,_ in bodies) != ['first','second']:
        raise ValueError('missing distinct instrumented callbacks')
    for name, body in bodies:
        if not re.search(r'call void @__tsan_read\d+', body) or not re.search(r'call void @__tsan_write\d+', body):
            raise ValueError(f'{name}: callback memory access was not TSan-instrumented')


def marker(n, mode):
    fallback = mode == 'fail-second'
    return ('axiom-test-dispatch runs=3 first_again=1 distinct=1 stable_team=1 '
            f'stable_count=1 count={n} null_runs={3 if fallback else 0} '
            f'team_size={1 if fallback else 32} stable_size=1 successful=3\n'
            + MODES[mode])


def verify(compiler, reference, output, compiler_revision, reference_revision):
    if output.exists():
        raise FileExistsError(output)
    if compiler == reference:
        raise ValueError('reference and candidate must be independently installed')
    checked(['git', 'diff', '--exit-code', 'HEAD', '--', 'src', 'include', 'runtime'])
    from parallel_composed_evidence import validate_install
    record = dict(schema=1, utc=datetime.now(timezone.utc).isoformat(),
                  compiler_revision=compiler_revision, reference_revision=reference_revision,
                  compiler_sha256=digest(compiler.read_bytes()),
                  reference_sha256=digest(reference.read_bytes()),
                  runtime_sha256=digest((compiler.parent/'libaxiom_parallel_rt.a').read_bytes()),
                  compiler_version=checked([compiler, '--version']).decode().strip(),
                  clang=checked(['clang-18', '--version']).decode().splitlines()[0],
                  flags=FLAGS, tsan_flags=TSAN_FLAGS, link_flags=LINK_FLAGS, settings=SETTINGS,
                  source_hashes={path: digest((ROOT/path).read_bytes()) for path in FINGERPRINTS},
                  cases=[])
    validate_install(record, prefix='dec30-multi',
                     provenance_name='ubuntu-20261230-multi-dispatch-provenance.json',
                     log_name='ubuntu-20261230-multi-dispatch-install.log')
    with tempfile.TemporaryDirectory(prefix='axiom-multi-dispatch-tsan-') as directory:
        work = Path(directory)
        for name, (kind, n, source, answer) in eligible_cases().items():
            src = work/(name+'.ax')
            src.write_text(source)
            direct = work/(name+'-direct')
            checked([reference, src, '-O3', '-o', direct])
            result = subprocess.run([direct], capture_output=True, text=True, timeout=40)
            if (result.returncode, result.stdout, result.stderr) != (0, answer, ''):
                raise RuntimeError(f'{name}: reference oracle failed: {result!r}')
            ref = dict(flags=['-O3'], returncode=result.returncode, stdout=result.stdout,
                       stdout_sha256=digest(result.stdout), stderr=result.stderr,
                       binary_sha256=digest(direct.read_bytes()))
            raw = checked([compiler, src, *FLAGS, '--emit-llvm']).decode()
            marked = mark(raw)
            ir = work/(name+'.ll')
            ir.write_text(marked)
            instrumented = work/(name+'-instrumented.ll')
            checked(['clang-18', '-S', '-emit-llvm', *TSAN_FLAGS, ir, '-o', instrumented])
            inst = instrumented.read_text()
            callback(inst)
            exe = work/name
            checked(['clang-18', *TSAN_FLAGS, ir, *RUNTIME, WRAPPER, DISPATCH_WRAPPER, *LINK_FLAGS, '-o', exe])
            row = dict(name=name, kind=kind, n=n, source_sha256=digest(source),
                       reference=ref, raw_ir=raw, raw_ir_sha256=digest(raw),
                       marked_ir_sha256=digest(marked), instrumented_ir=inst,
                       instrumented_ir_sha256=digest(inst), binary_sha256=digest(exe.read_bytes()),
                       runs=[])
            for mode in MODES:
                expected_marker = marker(n, mode)
                result = subprocess.run([exe], env=dict(os.environ, **SETTINGS, AXIOM_TEST_SETUP=mode),
                                        capture_output=True, text=True, timeout=40)
                if (result.returncode, result.stdout, result.stderr) != (0, answer, expected_marker):
                    raise RuntimeError(f'{name}/{mode}: native oracle or lifecycle mismatch: {result!r}')
                row['runs'].append(dict(mode=mode, returncode=result.returncode, stdout=result.stdout,
                                        stdout_sha256=digest(result.stdout), stderr=result.stderr))
                print(f'PASS {name}/{mode}: {expected_marker.strip()}', flush=True)
            record['cases'].append(row)
    from parallel_multi_dispatch_race_evidence import validate
    cases_count, runs_count = validate(record)
    with output.open('xb') as stream:
        stream.write(gzip.compress((json.dumps(record, indent=2)+'\n').encode(), mtime=0))
    print(f'PASS {cases_count} multi-dispatch shapes, {runs_count} instrumented normal/fallback runs')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler', type=Path)
    parser.add_argument('reference', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--compiler-revision', required=True)
    parser.add_argument('--reference-revision', required=True)
    args = parser.parse_args()
    verify(args.compiler.resolve(), args.reference.resolve(), args.output.resolve(),
           args.compiler_revision, args.reference_revision)
