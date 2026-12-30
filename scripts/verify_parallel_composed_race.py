#!/usr/bin/env python3
"""Run the complete explicit pass composition under native TSan and partial setup failure."""
import argparse
from datetime import datetime, timezone
import gzip
import json
import os
from pathlib import Path
import subprocess
import tempfile

from verify_parallel_schedule import (ROOT, mark, callback, checked, digest, TSAN_FLAGS,
                                      LINK_FLAGS, SETTINGS, MODES, RUNTIME, WRAPPER, SOURCES)
from parallel_float_edges import cases
from parallel_float_composed import ROUTES

FLAGS = ['-O3', *ROUTES['parallel-all']]
FINGERPRINTS = (*SOURCES, 'tests/parallel_float_composed.py',
                'scripts/verify_parallel_composed_race.py')


def eligible_cases():
    return {name: (source, answer) for name, source, answer, eligible in cases() if eligible}


def verify(compiler, reference, output, compiler_revision, reference_revision):
    if output.exists():
        raise FileExistsError(output)
    # The actual main/candidate installations are fingerprinted separately.
    # All linked project source must still match the fetched production tree.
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
    validate_install(record)
    with tempfile.TemporaryDirectory(prefix='axiom-composed-tsan-') as directory:
        work = Path(directory)
        for name, (source, answer) in eligible_cases().items():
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
            checked(['clang-18', *TSAN_FLAGS, ir, *RUNTIME, WRAPPER, *LINK_FLAGS, '-o', exe])
            row = dict(name=name, source_sha256=digest(source), reference=ref,
                       raw_ir=raw, raw_ir_sha256=digest(raw), marked_ir_sha256=digest(marked),
                       instrumented_ir=inst, instrumented_ir_sha256=digest(inst),
                       binary_sha256=digest(exe.read_bytes()), runs=[])
            for mode, marker in MODES.items():
                native = subprocess.run([exe], env=dict(os.environ, **SETTINGS, AXIOM_TEST_SETUP=mode),
                                        capture_output=True, text=True, timeout=40)
                if (native.returncode, native.stdout, native.stderr) != (0, answer, marker):
                    raise RuntimeError(f'{name}/{mode}: {native!r}')
                row['runs'].append(dict(mode=mode, returncode=native.returncode, stdout=native.stdout,
                                        stdout_sha256=digest(native.stdout), stderr=native.stderr))
                print(f'PASS {name}/{mode}: {marker.strip()}', flush=True)
            record['cases'].append(row)
    from parallel_composed_race_evidence import validate
    validate(record)
    with output.open('xb') as stream:
        stream.write(gzip.compress((json.dumps(record, indent=2)+'\n').encode(), mtime=0))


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
