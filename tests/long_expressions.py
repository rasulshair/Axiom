"""Check long legal grouped arithmetic without changing evaluation order."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


def cases():
    # Each group is within the parser's documented chain and nesting limits.
    # The complete left-associated tree can still be much taller than either.
    expr = 'x'
    for _ in range(35):
        expr = '(' + expr + '+1' * 120 + ')'
    yield ('grouped-addition',
           'fn sum(x:i64)->i64 { return ' + expr + '; }\n'
           'fn main()->i64 { print(sum(7)); return 0; }\n',
           f'{7 + 35 * 120}\n')
    yield ('ordered-subtraction',
           'fn main()->i64 { print((20-3-2)-(4-1)); return 0; }\n', '12\n')
    yield ('ordered-floating-point',
           'fn main()->i64 { print((1.0e20+1.0)-1.0e20+2.0); return 0; }\n', '2\n')
    yield ('calls-and-short-circuit', '''fn value(n:i64)->i64 { print(n); return n; }
fn test(n:i64)->bool { print(n); return n==1; }
fn main()->i64 {
    print(value(10)-value(3)-value(2));
    if test(1) || test(9) || test(8) { print(100); }
    if test(2) && test(7) && test(6) { print(200); }
    if (test(1) && test(2)) || test(1) { print(300); }
    return 0;
}
''', '10\n3\n2\n5\n1\n100\n2\n1\n2\n1\n300\n')


def observe(compiler):
    rows = []
    with TemporaryDirectory(prefix='axiom-long-expressions-') as tmp:
        work = Path(tmp)
        for name, source, expected in cases():
            src = work / (name + '.ax')
            src.write_text(source)
            digest = hashlib.sha256(src.read_bytes()).hexdigest()
            for route, prefix in [('direct', []), ('graph', ['--via-ir'])]:
                for level in ['-O0', '-O3']:
                    out = work / 'program'
                    out.unlink(missing_ok=True)
                    cmd = [compiler, src, *prefix, level, '-o', out]
                    built = subprocess.run(cmd, capture_output=True, timeout=90)
                    row = dict(case=name, source_sha256=digest, route=route,
                               level=level, expected=expected, compile_status=built.returncode,
                               compile_stderr=built.stderr.decode(errors='replace'))
                    if built.returncode == 0:
                        native = subprocess.run([out], capture_output=True, timeout=10)
                        row.update(run_status=native.returncode,
                                   stdout=native.stdout.decode(errors='replace'),
                                   stderr=native.stderr.decode(errors='replace'))
                    row['pass'] = (built.returncode == 0 and not built.stderr
                                   and row.get('run_status') == 0
                                   and row.get('stdout') == expected and not row.get('stderr'))
                    rows.append(row)
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler', type=Path)
    parser.add_argument('--record', type=Path)
    args = parser.parse_args()
    rows = observe(args.compiler.resolve())
    if args.record:
        args.record.write_text(json.dumps(rows, indent=2) + '\n')
    for row in rows:
        print(row['case'], row['route'], row['level'], 'PASS' if row['pass'] else 'FAIL')
    raise SystemExit(not all(row['pass'] for row in rows))
