"""Native checks for the full-width j variant, including partial k blocks."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'bench'))
from row_blocks import row_source
from ir_tiling import CASES, oracle, output_digest, decode_output, MODES


def verify(compiler, cpp_oracle, reference=None):
    modes = {'direct-o0': ['-O0'], 'graph-o0': ['-O0', '--via-ir'], **MODES}
    if reference:
        modes['reference-o0'] = ['-O0']
    with tempfile.TemporaryDirectory(prefix='axiom-row-k-test-') as tmp:
        work = Path(tmp)
        for n, tile in CASES:
            for pattern in ('ordinary', 'cancellation'):
                want = output_digest(oracle(n, pattern))
                cpp = subprocess.run([cpp_oracle, str(n), pattern], text=True, capture_output=True, check=True, timeout=30)
                if cpp.stderr or output_digest(list(map(float, cpp.stdout.splitlines()))) != want:
                    raise ValueError('wrong C++ oracle output')
                source = work/f'{n}-{tile}-{pattern}.ax'
                source.write_text(row_source(n, tile, pattern, 'row-k'))
                source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
                for route, flags in modes.items():
                    binary = work/f'{n}-{tile}-{pattern}-{route}'
                    subprocess.run([reference if route == 'reference-o0' else compiler, source, *flags, '-o', binary],
                                   check=True, timeout=60)
                    result = subprocess.run([binary], text=True, capture_output=True, check=True, timeout=30)
                    _, vals = decode_output(result.stdout, n, None)
                    if result.stderr or output_digest(vals) != want:
                        raise ValueError(f'wrong row-k matrix: {n=}/{tile=}/{pattern=}/{route=}')
                    print(f'PASS row-k {n=} {tile=} {pattern=} {route=} input={source_hash} output={want}')


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('compiler', type=Path)
    p.add_argument('cpp_oracle', type=Path)
    p.add_argument('--reference', type=Path)
    a=p.parse_args()
    verify(a.compiler.resolve(), a.cpp_oracle.resolve(), a.reference.resolve() if a.reference else None)
