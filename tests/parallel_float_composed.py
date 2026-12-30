"""Compare direct binary64 behavior with all four explicitly selected IR passes."""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from parallel_float_edges import cases, digest

ROOT = Path(__file__).resolve().parents[1]
ALL = ['--ir-cprop', '--ir-dse', '--ir-slp', '--ir-unroll=late']
ROUTES = {
    'reference-direct': [],
    'direct': [],
    'serial-all': ['--via-ir', '--parallel-workers', '1', *ALL],
    'parallel-all': ['--via-ir', '--parallel-workers', '32', *ALL],
}
NATIVE_MODE_MARKER = 'composed binary64 native comparisons; callback presence/refusal matched'


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def dispatch(ir):
    calls = [line for line in ir.splitlines() if 'call ' in line and '@ax_team_run(' in line]
    if ('@ax.parallel.k.' in ir) != bool(calls) or any('@ax.parallel.k.' not in line for line in calls):
        raise ValueError('inconsistent callback dispatch')
    return bool(calls)


def mode_names(reference=False):
    return tuple(mode for mode in ROUTES if reference or mode != 'reference-direct')


def pass_line(name, source, answer, eligible):
    return f'PASS composed {name}: {digest(source)} {digest(answer)} candidate={eligible}'


def run(compiler, reference=None):
    rows = []
    with tempfile.TemporaryDirectory(prefix='axiom composed binary64 ') as directory:
        work = Path(directory)
        for name, source, answer, eligible in cases():
            src = work / (name + '.ax')
            src.write_text(source)
            for mode in mode_names(reference is not None):
                flags = ROUTES[mode]
                binary = reference if mode == 'reference-direct' else compiler
                cmd = [binary, src, '-O3', *flags]
                target = work / (name + '-' + mode)
                built = subprocess.run([*cmd, '-o', target], text=True, capture_output=True, timeout=90)
                if (built.returncode, built.stdout, built.stderr) != (0, '', ''):
                    raise RuntimeError(f'{name}/{mode}: build failed: {built.stderr}')
                result = subprocess.run([target], text=True, capture_output=True, timeout=30)
                if (result.returncode, result.stdout, result.stderr) != (0, answer, ''):
                    raise RuntimeError(f'{name}/{mode}: native oracle mismatch: {result!r}')
                ir = subprocess.run([*cmd, '--emit-llvm'], text=True, capture_output=True, timeout=90)
                if ir.returncode or ir.stderr or 'define ' not in ir.stdout:
                    raise RuntimeError(f'{name}/{mode}: IR emission failed: {ir.stderr}')
                expected_dispatch = eligible and mode == 'parallel-all'
                if dispatch(ir.stdout) != expected_dispatch:
                    raise RuntimeError(f'{name}/{mode}: callback presence/refusal mismatch')
                rows.append(dict(case=name, mode=mode, flags=flags, opt='-O3',
                                 source_sha256=digest(source), stdout=result.stdout,
                                 stdout_sha256=digest(result.stdout), status=result.returncode,
                                 stderr=result.stderr, llvm_ir=ir.stdout, ir_sha256=digest(ir.stdout),
                                 dispatch=expected_dispatch, executable_sha256=file_hash(target)))
            print(pass_line(name, source, answer, eligible), flush=True)
    print(f'PASS {len(rows)} {NATIVE_MODE_MARKER}', flush=True)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler', type=Path)
    parser.add_argument('--reference', type=Path)
    parser.add_argument('--record', type=Path)
    parser.add_argument('--compiler-revision')
    parser.add_argument('--reference-revision')
    args = parser.parse_args()
    if args.record and not (args.reference and args.compiler_revision and args.reference_revision):
        parser.error('recording requires separate reference and verified revisions')
    if args.record and args.record.exists():
        parser.error('record already exists')
    compiler = args.compiler.resolve()
    reference = args.reference.resolve() if args.reference else None
    rows = run(compiler, reference)
    if args.record:
        record = dict(schema=1, utc=datetime.now(timezone.utc).isoformat(),
                      generator_sha256=file_hash(ROOT/'tests/parallel_float_edges.py'),
                      verifier_sha256=file_hash(__file__), compiler_sha256=file_hash(compiler),
                      reference_sha256=file_hash(reference),
                      runtime_sha256=file_hash(compiler.parent/'libaxiom_parallel_rt.a'),
                      compiler_revision=args.compiler_revision,
                      reference_revision=args.reference_revision, records=rows)
        # Verify completeness and independently captured installation provenance
        # before writing the record. Never replace a prior archive.
        sys.path.insert(0, str(ROOT/'scripts'))
        from parallel_composed_evidence import validate
        validate(record)
        with args.record.open('xb') as stream:
            stream.write(gzip.compress((json.dumps(record, indent=2) + '\n').encode(), mtime=0))


if __name__ == '__main__':
    main()
