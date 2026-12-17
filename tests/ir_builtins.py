"""Compare scalar math and clock effects across native compiler routes."""
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory

from scalar_compare import compare_programs, ROUTES
from ir_native import observe


def cases(fixture):
    yield 'numerics', fixture.read_text(), (0, '5\n2\n-2\n7\n-9\n2\ntrue\n', '')
    yield 'floating-edge', ('fn main()->i64{let nan=sqrt(-1.0);print(nan!=nan);'
                            'print(abs(-0.0));print(min(nan,4.0));print(max(3.0,nan));'
                            'print(abs(-9223372036854775808));return 0;}'), (0, 'true\n0\n4\n3\n-9223372036854775808\n', '')
    text = 'fn main()->i64{print(7);let mut x=0;x=abs(1/0);x=1;return 0;}'
    yield 'discarded-trap', text, (2, '7\n', f'axiom:1:{text.index("/") + 1}: invalid i64 division\n')
    yield 'discarded-clock', ('fn main()->i64{let mut sample=0.0;sample=clock();'
                              'sample=2.0;print(sample);clock();return 0;}'), (0, '2\n', '')


def check_clock(compiler, name, path):
    if name == 'discarded-clock':
        rc, graph, err = observe(compiler, '--dump-ir', '--ir-cprop', '--ir-dse', path)
        assert rc == 0 and not err and graph.count(' = clock @') == 2, (rc, graph, err)
        rc, llvm, err = observe(compiler, '--via-ir', '--ir-cprop', '--ir-dse', '--emit-llvm', '-O0', path)
        assert rc == 0 and not err and llvm.count('call double @ax_clock()') == 2, (rc, llvm, err)


def check(compiler, fixture, reference, work):
    compare_programs(compiler, cases(fixture), reference, work, check_clock)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('compiler')
    parser.add_argument('fixture', type=Path)
    parser.add_argument('--reference')
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        check(args.compiler, args.fixture, args.reference, Path(directory))
