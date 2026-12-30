#!/usr/bin/env python3
"""Record fingerprints of a real separately installed direct and parallel compiler pair."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def git_tree(revision):
    if not re.fullmatch('[a-f0-9]{40}', revision):
        raise ValueError('use a complete verified Git commit')
    value = subprocess.check_output(['git', 'rev-parse', '--verify', revision+'^{tree}'],
                                    cwd=ROOT, text=True).strip()
    if not re.fullmatch('[a-f0-9]{40}', value):
        raise ValueError('invalid Git tree')
    return value


def record(directory, log, compiler_revision, reference_revision, *, prefix='dec29'):
    # The raw log must have been captured by the actual install commands
    # and hash invocations, not constructed from the expected values.
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]*', prefix):
        raise ValueError('invalid installation prefix')
    directory = Path(directory)
    lines = log.read_text().splitlines()
    ref = directory/f'{prefix}-reference-install/bin'
    cand = directory/f'{prefix}-parallel-install/bin'
    if (ref/'libaxiom_parallel_rt.a').exists() or not (cand/'libaxiom_parallel_rt.a').is_file():
        raise ValueError('expected minimal reference and runtime-enabled candidate')
    for path in (ref/'axc', ref/'libaxiom_rt.a', cand/'axc', cand/'libaxiom_rt.a',
                 cand/'libaxiom_parallel_rt.a'):
        if not path.is_file() or f'{digest(path)}  {path.relative_to(directory).as_posix()}' not in lines:
            raise ValueError(f'actual installed file absent from hash log: {path.name}')
    return dict(schema=1, reference_revision=reference_revision, reference_tree=git_tree(reference_revision),
                compiler_revision=compiler_revision, compiler_tree=git_tree(compiler_revision),
                reference_runtime_enabled=False, compiler_runtime_enabled=True,
                reference_sha256=digest(ref/'axc'), compiler_sha256=digest(cand/'axc'),
                runtime_sha256=digest(cand/'libaxiom_parallel_rt.a'), install_log_sha256=digest(log))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory', type=Path, help='parent of the two separately installed trees')
    parser.add_argument('install_log', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--compiler-revision', required=True)
    parser.add_argument('--reference-revision', required=True)
    parser.add_argument('--prefix', default='dec29', help='shared prefix of reference/parallel install directories')
    args = parser.parse_args()
    result = record(args.directory, args.install_log, args.compiler_revision, args.reference_revision, prefix=args.prefix)
    with args.output.open('x') as stream:
        stream.write(json.dumps(result, indent=2)+'\n')
