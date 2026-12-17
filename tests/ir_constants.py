"""Test scalar constant propagation against known answers and the native reference."""
import argparse
import hashlib
import json
from itertools import count
from pathlib import Path
import re
import subprocess
import tempfile


ROUTES = [('direct', []), ('graph', ['--via-ir']),
          ('graph-dse', ['--via-ir', '--ir-dse']),
          ('graph-cprop', ['--via-ir', '--ir-cprop']),
          ('graph-both', ['--via-ir', '--ir-cprop', '--ir-dse'])]


def cases():
    # The last member is the load count before and after the new pass. The
    # source, expected output and graph check define each distinct case.
    yield ('same', 'let mut x=1; if true {x=3;} else {x=3;} print(x); return 0;',
           (0, '3\n', ''), (1, 0))
    for cond, answer in [('true', 3), ('false', 4)]:
        yield ('different-' + cond,
               f'let mut x=1; if {cond} {{x=3;}} else {{x=4;}} print(x); return 0;',
               (0, f'{answer}\n', ''), (1, 1))
    for cond, answer in [('true', '-0'), ('false', '0')]:
        yield ('zero-' + cond,
               f'let mut x=1.0; if {cond} {{x=-0.0;}} else {{x=0.0;}} print(x); return 0;',
               (0, answer + '\n', ''), (1, 1))
    yield ('negative-zero', 'let mut x=-0.0; print(x); return 0;',
           (0, '-0\n', ''), (1, 0))
    yield ('snapshot', 'let mut x=7; let a=x; x=8; let mut b=a; print(a); print(b); print(x); return 0;',
           (0, '7\n7\n8\n', ''), (3, 0))
    yield ('zero-trip', 'let mut x=1; while false {x=2;} print(x); return 0;',
           (0, '1\n', ''), (1, 1))
    yield ('loop-constant', 'let mut x=3; for i in 0..2 {print(x);} print(x); return 0;',
           (0, '3\n3\n3\n', ''), (3, 1))
    yield ('loop-conflict', 'let mut x=0; while x<2 {print(x); x=x+1;} print(x); return 0;',
           (0, '0\n1\n2\n', ''), (4, 4))
    yield ('scope', 'let mut x=5; for i in 0..2 {let mut x=7; print(x); x=9; print(x);} print(x); return 0;',
           (0, '7\n9\n7\n9\n5\n', ''), (4, 1))
    yield ('unknown-write', 'let mut x=2; x=x+3; print(x); return 0;',
           (0, '5\n', ''), (2, 1))
    yield ('same-negative', 'let mut x=0; if false {x=-1;} else {x=-1;} print(x); return 0;',
           (0, '-1\n', ''), (1, 1))
    yield ('bool-copy', 'let mut x=true; let mut y=!x; print(y); return 0;',
           (0, 'false\n', ''), (2, 0))
    body = 'let mut x=1; while 4 / x > 0 {print(x); x=0;} return 0;'
    column = body.index('/') + 1
    yield ('loop-trap', body, (2, '1\n', f'axiom:2:{column}: invalid i64 division\n'), (2, 2))
    body = 'let mut x=0; let unused=4/x; print(99); return 0;'
    column = body.index('/') + 1
    yield ('constant-trap', body, (2, '', f'axiom:2:{column}: invalid i64 division\n'), (1, 0))


def source_text(body):
    return 'fn main() -> i64 {\n' + body + '\n}\n'


def graph(compiler, source, flags):
    return subprocess.check_output([compiler, source, '--dump-ir', *flags],
                                   text=True, timeout=30)


def verify_rewrite(raw, after, counts):
    before_lines = raw.splitlines()
    after_lines = after.splitlines()
    assert len(before_lines) == len(after_lines), (raw, after)
    assert tuple(sum(' = load ' in line for line in lines)
                 for lines in (before_lines, after_lines)) == counts, (counts, raw, after)
    for before, new in zip(before_lines, after_lines):
        if before != new:
            match = re.fullmatch(r'(  %\d+: (?:i64|f64|bool) = )load %\d+( @\d+:\d+)', before)
            assert match, (before, new)
            assert new.startswith(match[1] + 'const ') and new.endswith(match[2]), (before, new)


def check(compiler, work, reference):
    serial = count()
    routes = [(route, compiler, flags) for route, flags in ROUTES]
    if reference:
        routes.insert(0, ('reference', reference, []))
    for name, body, expected, loads in cases():
        source = work / (name + '.ax')
        source.write_text(source_text(body))
        raw = graph(compiler, source, [])
        after = graph(compiler, source, ['--ir-cprop'])
        verify_rewrite(raw, after, loads)
        for level in ('-O0', '-O3'):
            for route, exe, flags in routes:
                binary = work / f'program-{next(serial)}'
                subprocess.run([exe, source, level, *flags, '-o', binary],
                               check=True, timeout=30)
                result = subprocess.run([binary], capture_output=True, text=True, timeout=10)
                actual = result.returncode, result.stdout, result.stderr
                assert actual == expected, (name, level, route, actual, expected)
                if reference:
                    print(json.dumps(dict(source=name, sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                                          level=level, route=route, status=actual[0],
                                          stdout=actual[1], stderr=actual[2])))
    if not reference:
        print('Constant propagation graph and native comparisons PASS')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler')
    parser.add_argument('--reference')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        check(args.compiler, Path(tmp), args.reference)
