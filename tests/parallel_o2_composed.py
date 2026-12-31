"""Verify native complete-pass worker dispatch at the O2 lower boundary."""
import argparse
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from parallel_generated import cases as generated, case, oracle_error, digest
from parallel_float_edges import cases as floating
from parallel_float_composed import ROUTES as PASS_ROUTES, dispatch, file_hash
from parallel_multi_dispatch import CASES as MULTI, program, inspect_ir

ROOT = Path(__file__).resolve().parents[1]
ROUTES = {name: ['-O2', *flags] for name, flags in PASS_ROUTES.items()}
SOURCES = ('tests/parallel_generated.py', 'tests/parallel_float_edges.py',
           'tests/parallel_float_composed.py', 'tests/parallel_multi_dispatch.py',
           'tests/parallel_o2_composed.py')
ARCHIVE = 'parallel-o2-composed.json.gz'


def cases():
    for ordinal, (kind, n) in enumerate(generated()):
        src, output, eligible, trap = case(kind, n, ordinal)
        yield f'generated-{kind}-{n}', src, output, oracle_error(src, n, trap), eligible, False, n
    for name, src, output, eligible in floating():
        yield f'float-{name}', src, output, '', eligible, False, None
    for kind, n in MULTI:
        src, output, diagnostic = program(kind, n)
        # Trapping multi-dispatch runs still dispatch the first callback.
        yield f'multi-{kind}-{n}', src, output, diagnostic, True, True, n


def check_ir(ir, route, eligible, multi, diagnostic):
    if 'define ' not in ir:
        raise ValueError('missing emitted definition')
    parallel = route == 'parallel-all'
    if multi:
        inspect_ir(ir, parallel, bool(diagnostic))
    elif dispatch(ir) != (parallel and eligible):
        raise ValueError('unexpected dispatch or refusal')


def pass_line(name):
    return f'PASS {name} O2 native oracle and callback contract'


def checked(args):
    result = subprocess.run(args, text=True, capture_output=True, timeout=90, check=True)
    if result.stderr:
        raise ValueError(result.stderr)
    return result.stdout


def run(compiler, reference=None):
    modes = tuple(name for name in ROUTES if reference is not None or name != 'reference-direct')
    rows = []
    with tempfile.TemporaryDirectory(prefix='axiom O2 parallel ') as directory:
        work = Path(directory)
        for name, source, expected, error, eligible, multi, n in cases():
            src = work / (name+'.ax')
            src.write_text(source)
            for mode in modes:
                binary = reference if mode == 'reference-direct' else compiler
                target = work/'native'
                cmd = [binary, src, *ROUTES[mode]]
                if checked([*cmd, '-o', target]):
                    raise ValueError(f'{name}/{mode}: unexpected compiler stdout')
                result = subprocess.run([target], capture_output=True, text=True, timeout=30)
                if (result.returncode, result.stdout, result.stderr) != (2 if error else 0, expected, error):
                    raise ValueError(f'{name}/{mode}: native oracle mismatch: {result!r}')
                ir = checked([*cmd, '--emit-llvm'])
                check_ir(ir, mode, eligible, multi, error)
                rows.append(dict(name=name, mode=mode, flags=ROUTES[mode], source_sha256=digest(source),
                                 result=[result.returncode, result.stdout, result.stderr],
                                 raw_ir=ir, ir_sha256=digest(ir), binary_sha256=file_hash(target)))
                target.unlink()
            print(pass_line(name), flush=True)
    return rows


def record_base(compiler, reference, provenance, sources, root=ROOT):
    if compiler == reference:
        raise ValueError('separate installations required')
    return dict(schema=1, utc=datetime.now(timezone.utc).isoformat(), provenance=provenance,
                compiler_sha256=file_hash(compiler), reference_sha256=file_hash(reference),
                runtime_sha256=file_hash(compiler.parent/'libaxiom_parallel_rt.a'),
                compiler_version=checked([compiler, '--version']).strip(),
                reference_version=checked([reference, '--version']).strip(),
                source_hashes={path:file_hash(root/path) for path in sources})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler', type=Path)
    parser.add_argument('--reference', type=Path)
    parser.add_argument('--record', type=Path)
    parser.add_argument('--provenance', type=Path)
    args = parser.parse_args()
    compiler = args.compiler.resolve()
    reference = args.reference.resolve() if args.reference else None
    if args.record:
        if not reference or not args.provenance or args.record.exists():
            parser.error('recording requires a separate installed baseline, provenance and a new path')
        sys.path.insert(0, str(ROOT/'scripts'))
        from parallel_o2_composed_evidence import validate, validate_provenance
        base = record_base(compiler, reference, json.loads(args.provenance.read_text()), SOURCES)
        validate_provenance(base, ROOT, SOURCES)
        base['rows'] = run(compiler, reference)
        validate(base)
        with args.record.open('xb') as stream:
            stream.write(gzip.compress((json.dumps(base, separators=(',', ':'))+'\n').encode(), mtime=0))
    else:
        if args.provenance:
            parser.error('--provenance requires --record')
        run(compiler, reference)


if __name__ == '__main__':
    main()
