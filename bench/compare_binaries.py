"""Check whether two trusted axc builds produce identical native benchmark binaries."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile

from run_bench import MODES, ROOT, SIZES, materialize


def compile_digest(compiler, source, flags, binary):
    subprocess.run([compiler, source, *flags, '-march=native', '-o', binary], check=True)
    return hashlib.sha256(binary.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('candidate', type=Path)
    args = parser.parse_args()
    baseline, candidate = args.baseline.resolve(), args.candidate.resolve()
    os.chdir(ROOT)
    print('case mode sha256')
    with tempfile.TemporaryDirectory() as temp:
        work = Path(temp)
        for name, sizes in SIZES.items():
            for size in sizes:
                source = materialize(name, size, work)
                for mode, flags in MODES.items():
                    left = compile_digest(baseline, source, flags, work / 'baseline')
                    right = compile_digest(candidate, source, flags, work / 'candidate')
                    if left != right:
                        raise SystemExit(f'{source.stem} {mode} differs: {left} != {right}')
                    print(source.stem, mode, left)
                    # A successful invocation must produce a fresh output.
                    (work / 'baseline').unlink()
                    (work / 'candidate').unlink()


if __name__ == '__main__':
    main()
