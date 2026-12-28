"""Independent binary64 comparisons for parallel callbacks and serial refusal."""
import argparse
import gzip
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
from datetime import datetime, timezone

TINY = math.ulp(0.0)
LARGEST = sys.float_info.max
INPUTS = (
    (1 + 2**-27, 1 - 2**-27, -1.0),  # separates multiply/add from contraction
    (-0.0, 1.0, -0.0), (0.0, -1.0, -0.0),
    (TINY, 0.5, 0.0), (-TINY, 0.5, -0.0),
    (LARGEST, 2.0, -LARGEST), (-LARGEST, 2.0, LARGEST),
    (math.inf, 0.0, 1.0), (math.inf, 1.0, -math.inf),
    (math.nan, 1.0, 2.0), (1.0, math.nan, 2.0), (2.0, 3.0, math.nan),
    (2**53, 1.0, -2**53), (-2**53, 1.0, 2**53),
    (1.5, 2.0, -3.0), (-TINY, 1.0, 0.0), (1.0, -1.0, 1.0),
)
MODES = {'direct': [], 'graph-1': ['--via-ir', '--parallel-workers', '1']}
for workers in (2, 4, 17, 32):
    flags = ['--via-ir', '--parallel-workers', str(workers)]
    MODES[f'graph-{workers}'] = flags
    MODES[f'graph-passes-{workers}'] = flags + ['--ir-cprop', '--ir-dse']


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def literal(value):
    if math.isnan(value):
        return 'sqrt(-1.0)'
    if math.isinf(value):
        return '(-1.0/0.0)' if value < 0 else '(1.0/0.0)'
    return repr(float(value))


def predicates(expr, value):
    # Print booleans instead of comparing library-specific NaN/inf formatting.
    if math.isnan(value):
        return f'print({expr}!={expr});'
    if math.isinf(value):
        return f'print({expr} {"< -" if value < 0 else "> "}{literal(LARGEST)});'
    if value == 0:
        sign = '<' if math.copysign(1, value) < 0 else '>'
        return f'print({expr}==0.0);print(1.0/{expr}{sign}0.0);'
    return f'print({expr}=={literal(value)});'


def cases():
    n = len(INPUTS)
    array = f'[f64;{n}]'
    for eligible, name, operation in (
        (True, 'independent-arithmetic', 'y[i]=a[i]*b[i]+c[i];z[i]=-a[i]+b[i];'),
        (False, 'sqrt-refusal', 'y[i]=sqrt(a[i]);z[i]=a[i]+b[i];'),
    ):
        source = (f'fn k(a:{array},b:{array},c:{array},y:mut {array},z:mut {array})'
                  f'{{for i in 0..{n}{{{operation}}}}}\nfn main()->i64{{\n')
        source += ''.join(f'let mut {name}:{array};\n' for name in 'abcyz')
        for i, values in enumerate(INPUTS):
            source += ''.join(f'{name}[{i}]={literal(value)};\n'
                              for name, value in zip('abc', values))
        source += 'k(a,b,c,y,z);\n'
        for i, (a, b, c) in enumerate(INPUTS):
            if eligible:
                y, z = a*b+c, -a+b
            else:
                y, z = (math.nan if a < 0 else math.sqrt(a)), a+b
            source += predicates(f'y[{i}]', y) + predicates(f'z[{i}]', z) + '\n'
        source += 'return 0;\n}\n'
        yield name, source, 'true\n' * source.count('print('), eligible


def run(compiler, reference=None, raw=None):
    observations = []
    with tempfile.TemporaryDirectory(prefix='axiom parallel float ') as directory:
        work = Path(directory)
        if raw:
            raw.mkdir(parents=True, exist_ok=False)
        modes = [(name, compiler, flags) for name, flags in MODES.items()]
        if reference:
            modes.insert(0, ('reference-direct', reference, []))
        for name, source, expected, eligible in cases():
            path = work / (name + '.ax')
            path.write_text(source)
            if raw:
                (raw / path.name).write_text(source)
                (raw / (name + '.expected')).write_text(expected)
            for mode, binary, flags in modes:
                dispatch_expected = eligible and mode.startswith('graph-') and mode != 'graph-1'
                for opt in ('-O0', '-O3'):
                    tag = f'{name}-{mode}{opt}'
                    target = work / tag
                    args = [binary, path, opt, *flags]
                    build = subprocess.run([*args, '-o', target], capture_output=True,
                                           text=True, timeout=60, check=True)
                    assert not build.stdout and not build.stderr, (tag, build)
                    actual = subprocess.run([target], capture_output=True, text=True, timeout=20)
                    assert (actual.returncode, actual.stdout, actual.stderr) == (0, expected, ''), (
                        tag, expected, actual)
                    ir = subprocess.run([*args, '--emit-llvm'], capture_output=True,
                                        text=True, timeout=60, check=True)
                    dispatch = '@ax.parallel.k.' in ir.stdout
                    assert not ir.stderr and dispatch == dispatch_expected, (tag, dispatch, dispatch_expected)
                    if raw:
                        (raw / (tag + '.out')).write_text(actual.stdout)
                        (raw / (tag + '.ll')).write_text(ir.stdout)
                    observations.append(dict(case=name, source_sha256=digest(source), mode=mode,
                                             opt=opt, dispatch=dispatch, stdout_sha256=digest(actual.stdout),
                                             status=actual.returncode, assertions=source.count('print('),
                                             ir_sha256=digest(ir.stdout), stdout=actual.stdout,
                                             stderr=actual.stderr, llvm_ir=ir.stdout))
    return observations


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler', type=Path)
    parser.add_argument('--reference', type=Path)
    parser.add_argument('--raw-dir', type=Path)
    parser.add_argument('--record', type=Path, help='gzip JSON of actual output and LLVM IR')
    parser.add_argument('--reference-revision')
    args = parser.parse_args()
    if args.record and not (args.reference and args.reference_revision):
        parser.error('recording requires a verified reference compiler and revision')
    rows = run(args.compiler.resolve(), args.reference.resolve() if args.reference else None, args.raw_dir)
    if args.record:
        record = dict(schema=1, utc=datetime.now(timezone.utc).isoformat(),
                      generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                      compiler_sha256=hashlib.sha256(args.compiler.read_bytes()).hexdigest(),
                      reference_sha256=hashlib.sha256(args.reference.read_bytes()).hexdigest(),
                      reference_revision=args.reference_revision, records=rows)
        with args.record.open('xb') as f:
            f.write(gzip.compress((json.dumps(record, indent=2) + '\n').encode(), mtime=0))
    for name, source, expected, eligible in cases():
        print(f'PASS {name}: {digest(source)} {digest(expected)} '
              f'{source.count("print(")} assertions; candidate={eligible}')
    print(f'PASS {len(rows)} binary64 native comparisons; callback presence/refusal matched')
