"""Check disjoint local references and conservative alias cases on all graph modes."""
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory

from scalar_compare import compare_programs, ROUTES


def cases(fixture):
    yield 'disjoint-and-forwarded', fixture.read_text(), (0, '6\n5\n6\n5\n12\n19\n', '')
    yield 'recursive-forwarding', (
        'fn rec(a:[f64;2],b:mut [f64;2],n:i64){'
        'if n>0{rec(a,b,n-1);return;}b[0]=a[0]+1.0;b[1]=a[0];}'
        'fn main()->i64{let mut a:[f64;2];a[0]=3.0;rec(a,a,2);print(a[1]);return 0;}'
    ), (0, '4\n', '')


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('compiler')
    parser.add_argument('fixture', type=Path)
    parser.add_argument('--reference')
    args = parser.parse_args()
    with TemporaryDirectory() as temp:
        compare_programs(args.compiler, cases(args.fixture), args.reference, Path(temp))
