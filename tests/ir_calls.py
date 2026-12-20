"""Compare scalar calls in all backends with separately specified answers."""
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory

from scalar_compare import compare_programs, ROUTES


def cases(fixture):
    yield 'calls', fixture.read_text(), (0, '2\n3\n4\n7\n120\nfalse\ntrue\n8\n', '')
    yield 'mutual', ('fn even(n:i64)->bool {if n==0{return true;}return odd(n-1);}'
                     'fn odd(n:i64)->bool {if n==0{return false;}return even(n-1);}'
                     'fn main()->i64{print(even(8));print(odd(8));return 37;}'), (37, 'true\nfalse\n', '')
    for name, text, marker, output in (
        ('argument-trap', 'fn trace(x:i64)->i64{print(x);return x;}\n'
         'fn f(a:i64,b:i64,c:i64)->i64{return a+b+c;}\n'
         'fn main()->i64{print(f(trace(7),1/0,trace(9)));return 0;}', '/', '7\n'),
        ('callee-trap', 'fn fail()->i64 {print(8);return 5%0;}\n'
         'fn main()->i64{let mut x=0;x=fail();print(9);return 0;}', '%', '8\n'),
    ):
        line, column = next((i, s.index(marker) + 1)
                            for i, s in enumerate(text.splitlines(), 1) if marker in s)
        yield name, text, (2, output, f'axiom:{line}:{column}: invalid i64 division\n')
    yield 'value-effect', ('fn f()->i64{print(7);return 5;}'
                           'fn main()->i64{let mut x=0;x=f();x=1;print(x);return 0;}'), (0, '7\n1\n', '')
    yield 'floating', ('fn sign(b:bool)->f64{if b{return -0.0;}return 0.0;}'
                       'fn uncommon()->f64{return 0.0/0.0;}'
                       'fn main()->i64{print(sign(true));print(sign(false));'
                       'let n=uncommon();print(n!=n);return 0;}'), (0, '-0\n0\ntrue\n', '')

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
