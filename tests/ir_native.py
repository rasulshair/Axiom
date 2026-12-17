"""Compare native results and exact trap diagnostics on both lowering paths."""
import argparse
import hashlib
from itertools import count
import json
from pathlib import Path
import subprocess
import tempfile


def observe(*args):
    p = subprocess.run(args, capture_output=True, text=True, timeout=30)
    return p.returncode, p.stdout, p.stderr


def cases(fixture, work):
    """Consume each variant before the next overwrites its scratch source."""
    yield (fixture, (0, '', ''))
    yield (fixture.with_name('dead_store.ax'), (2, '8\n13\n', 'axiom:13:11: invalid i64 division\n'))
    yield (fixture.with_name('state.ax'), (0, '18\n4\n6\nfalse\n18.5\n', ''))
    yield (fixture.with_name('returns.ax'), (0, '', ''))
    yield (fixture.with_name('output.ax'), (2, '7\n-0\ntrue\n', 'axiom:5:13: invalid i64 division\n'))
    mean = Path(__file__).resolve().parents[1] / 'examples/mean.ax'
    yield (mean, (0, mean.with_suffix('.out').read_text(), ''))
    edited = work / 'mean.ax'
    edited.write_text(mean.read_text().replace('let reading = 10.0;', 'let reading = 6.0;'))
    yield (edited, (0, '4\n4.5\nfalse\n', ''))
    yield (fixture.with_name('loops.ax'), (37, '1\n2\n3\n14\n-2\n-1\n0\n', ''))
    source = work / 'early.ax'
    source.write_text('fn main()->i64 {for i in 2..7 {if i == 4 {return i;} print(i);} return 0;}')
    yield (source, (4, '2\n3\n', ''))
    source.write_text('fn main()->i64 {for i in 9223372036854775806..9223372036854775807 '
                      '{print(i);} return 0;}')
    yield (source, (0, '9223372036854775806\n', ''))
    # The condition must be evaluated again after the first iteration.
    source.write_text('fn main()->i64 { let mut x = 1;\nwhile 4 / x > 0 { print(x); x = 0; } return 0;}')
    yield (source, (2, '1\n', 'axiom:2:9: invalid i64 division\n'))
    source = work / 'guard.ax'
    # A nonzero success value makes ignoring a taken path observable.
    source.write_text('fn main() -> i64 { if 4 / 2 == 2 && !(1 > 2) { return 37; } return 0; }')
    yield (source, (37, '', ''))
    source = work / 'trap.ax'
    for expression in ('1 / 0', '-9223372036854775808 % -1'):
        # The comparison's checked division splits the right-hand predecessor of a join.
        line = f'    if true && {expression} == 0 {{ return 1; }}'
        column = line.index('/' if '/' in expression else '%') + 1
        source.write_text('fn main() -> i64 {\n' + line + '\n    return 0;\n}\n')
        yield (source, (2, '', f'axiom:2:{column}: invalid i64 division\n'))


def check(compiler, fixture, work, reference=None):
    serial = count()
    routes = [('direct', compiler, []), ('graph', compiler, ['--via-ir']),
              ('graph-dse', compiler, ['--via-ir', '--ir-dse'])]
    if reference:
        routes.insert(0, ('reference', reference, []))

    for source, expected in cases(fixture, work):
        for level in ('-O0', '-O3'):
            for route, exe, flags in routes:
                # Each link gets a fresh path, including repeated source/flag pairs.
                binary = work / f'program-{next(serial)}'
                subprocess.run([exe, source, level, *flags, '-o', binary], check=True, timeout=30)
                result = observe(binary)
                if result != expected:
                    raise AssertionError((source, level, route, expected, result))
                if reference:
                    print(json.dumps(dict(source=source.name,
                                          sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
                                          level=level, route=route, status=result[0],
                                          stdout=result[1], stderr=result[2])))

    # No silent fallback and no partial writes when the second function fails.
    # Never truncate a recently executed file to create the marker (ETXTBSY).
    marker = work / 'existing-output'
    marker.write_bytes(b'keep')
    unsupported = fixture.with_name('array.ax')
    code, out, err = observe(compiler, '--via-ir', unsupported, '-o', marker)
    if (code != 1 or out or ':5:5: error: experimental IR does not support this statement' not in err
            or marker.read_bytes() != b'keep'):
        raise AssertionError((code, out, err))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler')
    parser.add_argument('fixture', type=Path)
    parser.add_argument('--reference', help='Also compare a pinned reference and write JSON lines')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        check(args.compiler, args.fixture, Path(tmp), args.reference)
