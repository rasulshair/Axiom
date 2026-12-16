"""Compare native results and exact trap diagnostics on both lowering paths."""
from itertools import count
from pathlib import Path
import subprocess
import sys
import tempfile


def observe(*args):
    p = subprocess.run(args, capture_output=True, text=True, timeout=30)
    return p.returncode, p.stdout, p.stderr


def check(compiler, fixture, work):
    serial = count()

    def compare(source, expected):
        for level in ('-O0', '-O3'):
            for flags in ([], ['--via-ir']):
                # Each link gets a fresh path, including repeated source/flag pairs.
                binary = work / f'program-{next(serial)}'
                subprocess.run([compiler, source, level, *flags, '-o', binary], check=True, timeout=30)
                result = observe(binary)
                if result != expected:
                    raise AssertionError((source, level, flags, expected, result))

    compare(fixture, (0, '', ''))
    compare(fixture.with_name('state.ax'), (0, '18\n4\n6\nfalse\n18.5\n', ''))
    compare(fixture.with_name('returns.ax'), (0, '', ''))
    compare(fixture.with_name('output.ax'), (2, '7\n-0\ntrue\n', 'axiom:5:13: invalid i64 division\n'))
    mean = Path(__file__).resolve().parents[1] / 'examples/mean.ax'
    compare(mean, (0, mean.with_suffix('.out').read_text(), ''))
    edited = work / 'mean.ax'
    edited.write_text(mean.read_text().replace('let reading = 10.0;', 'let reading = 6.0;'))
    compare(edited, (0, '4\n4.5\nfalse\n', ''))
    source = work / 'guard.ax'
    # A nonzero success value makes ignoring a taken path observable.
    source.write_text('fn main() -> i64 { if 4 / 2 == 2 && !(1 > 2) { return 37; } return 0; }')
    compare(source, (37, '', ''))
    source = work / 'trap.ax'
    for expression in ('1 / 0', '-9223372036854775808 % -1'):
        # The comparison's checked division splits the right-hand predecessor of a join.
        line = f'    if true && {expression} == 0 {{ return 1; }}'
        column = line.index('/' if '/' in expression else '%') + 1
        source.write_text('fn main() -> i64 {\n' + line + '\n    return 0;\n}\n')
        compare(source, (2, '', f'axiom:2:{column}: invalid i64 division\n'))

    # No silent fallback and no partial writes when the second function fails.
    # Never truncate a recently executed file to create the marker (ETXTBSY).
    marker = work / 'existing-output'
    marker.write_bytes(b'keep')
    loop = fixture.with_name('conditional.ax')
    code, out, err = observe(compiler, '--via-ir', loop, '-o', marker)
    if (code != 1 or out or ':4:5: error: experimental IR does not support this statement' not in err
            or marker.read_bytes() != b'keep'):
        raise AssertionError((code, out, err))


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        check(sys.argv[1], Path(sys.argv[2]), Path(tmp))
