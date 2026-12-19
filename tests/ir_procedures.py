"""Compare procedure effects and empty returns with independently specified answers."""
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory

from scalar_compare import compare_programs, ROUTES


def cases(fixture):
    yield 'procedures', fixture.read_text(), (0, '1\n2\n3\n2\n1\n9\n', '')
    yield 'empty', ('fn empty(){} fn main()->i64{empty();print(3);return 37;}'), (37, '3\n', '')
    yield 'both-arms', ('fn choose(b:bool){if b{return print(1);}else{return print(2);}print(99);}'
                        'fn main()->i64{choose(true);choose(false);return 0;}'), (0, '1\n2\n', '')
    yield 'loop-return', ('fn f(n:i64){for i in 0..n{if i==2{return;}print(i);}print(8);}'
                          'fn main()->i64{f(4);f(0);return 0;}'), (0, '0\n1\n8\n', '')
    text = 'fn fail(){print(7);1/0;print(8);} fn main()->i64{fail();print(9);return 0;}'
    yield 'discarded-expression-trap', text, (2, '7\n', f'axiom:1:{text.index("/") + 1}: invalid i64 division\n')


def check(compiler, fixture, reference, work):
    compare_programs(compiler, cases(fixture), reference, work)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('compiler')
    parser.add_argument('fixture', type=Path)
    parser.add_argument('--reference')
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        check(args.compiler, args.fixture, args.reference, Path(directory))
