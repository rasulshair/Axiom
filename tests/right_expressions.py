"""Check grouped right operands, short-circuiting and observable traps."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from scalar_compare import compare_programs


def grouped(base):
    # Long left-associated subtree reached through a right operand.
    for _ in range(35):
        base = '(' + base + '+1' * 120 + ')'
    return base


def cases():
    prelude = ('fn trace(x:i64)->i64 { print(x); return x; }\n'
               'fn flag(b:bool)->bool { print(b); return b; }\n')
    rhs = grouped('trace(7)')
    yield ('rhs-subtraction',
           prelude + 'fn main()->i64 { print(trace(10000)-' + rhs + '); return 0; }\n',
           (0, '10000\n7\n5793\n', ''))
    yield ('rhs-skip',
           prelude + 'fn main()->i64 { if flag(true) || ' + rhs + '==4207 {print(42);} return 0; }\n',
           (0, 'true\n42\n', ''))
    yield ('rhs-taken',
           prelude + 'fn main()->i64 { if flag(true) && ' + rhs + '==4207 {print(42);} return 0; }\n',
           (0, 'true\n7\n42\n', ''))
    source = prelude + 'fn main()->i64 { print(trace(10000)-(' + rhs + '+1/0)); return 0; }\n'
    line, column = next((i, s.index('/') + 1)
                        for i, s in enumerate(source.splitlines(), 1) if '/' in s)
    yield ('rhs-trap', source,
           (2, '10000\n7\n', f'axiom:{line}:{column}: invalid i64 division\n'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler', type=Path)
    args = parser.parse_args()
    with TemporaryDirectory(prefix='axiom-right-expressions-') as directory:
        compare_programs(args.compiler.resolve(), cases(), None, Path(directory), record=True)
