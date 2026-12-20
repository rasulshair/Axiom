"""Compare array access order, allocation lifetime and numerical output on both paths."""
from argparse import ArgumentParser
from pathlib import Path
from tempfile import TemporaryDirectory

from scalar_compare import compare_programs
from ir_native import observe
import subprocess


def cases(fixture):
    yield 'array-kernel', fixture.read_text(), (0, '0\n0\n0\n12\n16\n0\n0\n0\n8\n7\n', '')
    run = fixture.parent.parent / 'run'
    yield 'alias', (run / 'alias.ax').read_text(), (0, '10\n', '')
    yield 'forwarded', (run / 'forwarded.ax').read_text(), (0, '5\n12\n', '')
    fit = fixture.parents[3] / 'examples/fit.ax'
    yield 'fit', fit.read_text(), (0, '2\n1\n11\n', '')
    prefix = 'fn note(i:i64)->i64{print(i);return i;} fn main()->i64{let mut a:[f64;2,2];'
    for name, operation, output, index, extent in (
        ('bad-row', 'print(a[note(3),note(1)]);', '3\n', 3, 2),
        ('bad-column', 'print(a[note(1),note(2)]);', '1\n2\n', 2, 2),
        ('negative-row', 'print(a[note(-1),note(0)]);', '-1\n', -1, 2),
        ('store-before-rhs', 'a[note(0),note(2)]=note(99) as f64;', '0\n2\n', 2, 2),
    ):
        text = prefix + operation + 'return 0;}'
        col = text.index(f'note({index})', len(prefix)) + 1
        yield name, text, (2, output, f'axiom:1:{col}: index {index} outside [0, {extent})\n')


def audit_lifetime(compiler, fixture, work):
    # Link the compiled object with the actual runtime and a test-only observer.
    # Verify exact allocation count, maximum nesting and reverse-order frees.
    # A lost, duplicated or premature heap free aborts the executable.
    root = fixture.resolve().parents[3]
    expected = next(cases(fixture))[2]
    for level in ('-O0', '-O3'):
        for kind, flags in (('direct', []), ('graph', ['--via-ir', '--ir-cprop', '--ir-dse'])):
            obj = work / 'heap.o'
            binary = work / f'audit-{kind}-{level}'
            subprocess.run([compiler, fixture, level, '-c', *flags, '-o', obj],
                           check=True, timeout=30)
            subprocess.run(['cc', '-std=c11', '-O2', '-no-pie', obj,
                            root / 'runtime/axiom_rt.c', root / 'tests/array_lifetime.c',
                            '-Wl,--wrap=ax_alloc,--wrap=ax_free', '-lm', '-o', binary],
                           check=True, timeout=30)
            assert observe(binary) == expected, (kind, level, 'heap lifetime audit')

def check(compiler, fixture, reference, work):
    compare_programs(compiler, cases(fixture), reference, work)
    audit_lifetime(compiler, fixture, work)
    for name, text, expected in list(cases(fixture))[:4]:
        path = work / (name + '.ax')
        path.write_text(text)
        for flags in ([], ['--via-ir', '--ir-cprop', '--ir-dse']):
            binary = work / f'unchecked-{name}-{len(flags)}'
            subprocess.run([compiler, path, '-O3', '--unchecked', '--no-inline', *flags,
                            '-o', binary], check=True, timeout=30)
            assert observe(binary) == expected, (name, flags)


if __name__ == '__main__':
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('compiler')
    parser.add_argument('fixture', type=Path)
    parser.add_argument('--reference')
    args = parser.parse_args()
    with TemporaryDirectory() as directory:
        check(args.compiler, args.fixture, args.reference, Path(directory))
