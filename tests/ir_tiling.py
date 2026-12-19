"""Compare source-level tiling on both native paths against a scalar model."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'bench'))
from compare_tiling import generate, decode_output, MODES, output_digest

CASES = ((1, 4), (3, 1), (7, 3), (8, 4), (17, 5))


def oracle(n, pattern):
    result = []
    for i in range(n):
        for j in range(n):
            value = 0.0 if pattern == 'ordinary' else 3.0
            for k in range(n):
                if pattern == 'ordinary':
                    a, b = (i*n+k) % 7, (k*n+j) % 5
                else:
                    a = (1e20, 1.0, -1e20, 1.0)[k % 4] * (-1 if i % 2 else 1)
                    b = j % 3 - 1
                value += float(a) * float(b)
            result.append(value)
    return result


def verify(compiler, cpp_oracle, reference=None):
    # Check both the ordered model and the exact-output comparator. A reversed
    # reduction on these inputs is observably different from the lawful order.
    assert oracle(1, 'ordinary') == [0.0]
    assert oracle(7, 'cancellation')[2] == 0.0
    values = oracle(7, 'cancellation')
    assert output_digest(values) != output_digest([v+1 if i == 0 else v for i, v in enumerate(values)])
    assert output_digest([0.0]) != output_digest([-0.0])
    try:
        decode_output('0.1\n1\n', 2, 1_000_000_000)
    except ValueError:
        pass
    else:
        raise AssertionError('truncated matrix accepted')
    modes = {'direct-o0': ['-O0'], 'graph-o0': ['-O0', '--via-ir'], **MODES}
    if reference:
        modes['reference-o0'] = ['-O0']
    with tempfile.TemporaryDirectory(prefix='axiom-tiling-test-') as tmp:
        folder = Path(tmp)
        for n, tile in CASES:
            for pattern in ('ordinary', 'cancellation'):
                want = output_digest(oracle(n, pattern))
                cpp = subprocess.run([cpp_oracle, str(n), pattern], check=True,
                                     text=True, capture_output=True, timeout=30)
                if cpp.stderr or output_digest(list(map(float, cpp.stdout.splitlines()))) != want:
                    raise ValueError(f'independent C++ oracle disagrees: {n=}/{pattern=}')
                for tiled in (False, True):
                    source = folder / 'input.ax'
                    source.write_text(generate(n, tile, pattern, tiled))
                    inputs = hashlib.sha256(source.read_bytes()).hexdigest()
                    for route, flags in modes.items():
                        binary = folder / f'{n}-{tile}-{pattern}-{tiled}-{route}'
                        subprocess.run([reference if route.startswith('reference') else compiler,
                                        source, *flags, '-o', binary], check=True, timeout=60)
                        actual = subprocess.run([binary], check=True, capture_output=True, text=True, timeout=30)
                        if actual.stderr:
                            raise ValueError(actual.stderr)
                        # The test uses the same timed source as the benchmark,
                        # but records no performance results from this sweep.
                        _, values = decode_output(actual.stdout, n, None)
                        if output_digest(values) != want:
                            raise ValueError(f'{n=}/{tile=}/{pattern=}/{tiled=}/{route=}: {values}')
                        binary.unlink()
                        print(f'PASS tiling {n=} {tile=} {pattern=} {tiled=} {route=} input={inputs} output={want}')
        # Drop the last shared-dimension element in each tile, and reverse
        # the reduction in an untiled program. The oracle must catch both.
        for n, pattern, source_text in (
                (7, 'ordinary', generate(7, 3, 'ordinary', True).replace('k in klo..khi', 'k in klo..khi-1')),
                (4, 'cancellation', generate(4, 3, 'cancellation', False).replace(
                    'for k in 0..4 {\n            let x', 'for rk in 0..4 {\n            let k = 3-rk;\n            let x'))):
            source = folder / f'wrong-{pattern}.ax'
            source.write_text(source_text)
            binary = folder / f'wrong-{pattern}'
            subprocess.run([compiler, source, '-O0', '-o', binary], check=True, timeout=60)
            result = subprocess.run([binary], check=True, capture_output=True, text=True, timeout=30)
            _, values = decode_output(result.stdout, n, None)
            if result.stderr or output_digest(values) == output_digest(oracle(n, pattern)):
                raise ValueError(f'oracle failed to reject deliberate {pattern} error')
            print(f'PASS tiling oracle rejects {pattern} mutation')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler', type=Path)
    parser.add_argument('cpp_oracle', type=Path)
    parser.add_argument('--reference', type=Path)
    args = parser.parse_args()
    verify(args.compiler.resolve(), args.cpp_oracle.resolve(),
           args.reference.resolve() if args.reference else None)
