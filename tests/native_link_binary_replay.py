"""Compare representative old/new native artifacts without timing claims."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'bench'))
from boundary_bench import source, expected, parse_output


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compare(baseline, candidate):
    results = []
    modes = {
        'direct': ['-O3', '-march=native', '--unchecked'],
        'graph': ['-O3', '-march=native', '--unchecked', '--via-ir',
                  '--ir-cprop', '--ir-dse'],
    }
    with tempfile.TemporaryDirectory(prefix='axiom-link-binary-') as tmp:
        work = Path(tmp)
        for n, repeats in ((8, 8192), (32, 2048), (2048, 128)):
            src = work / 'kernel.ax'
            src.write_text(source(n, repeats))
            for mode, flags in modes.items():
                artifacts = []
                for name, compiler in [('baseline', baseline), ('candidate', candidate)]:
                    out = work / name
                    proc = subprocess.run([compiler, src, *flags, '-o', out],
                                          capture_output=True, check=True, timeout=45)
                    assert not proc.stderr
                    proc = subprocess.run([out], capture_output=True, check=True, timeout=15)
                    assert not proc.stderr
                    parse_output(proc.stdout, expected(n, repeats))
                    artifacts.append(dict(sha256=digest(out),
                                          output_sha256=hashlib.sha256(
                                              proc.stdout.partition(b'\n')[2]).hexdigest()))
                if artifacts[0] != artifacts[1]:
                    raise ValueError(f'native output changed: {n}, {mode}')
                results.append(dict(length=n, repetitions=repeats, mode=mode,
                                    flags=flags, source_sha256=digest(src),
                                    baseline=artifacts[0], candidate=artifacts[1]))
    return dict(schema=1, baseline_sha256=digest(baseline),
                candidate_sha256=digest(candidate), results=results)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('candidate', type=Path)
    args = parser.parse_args()
    print(json.dumps(compare(args.baseline.resolve(), args.candidate.resolve()), indent=2))
