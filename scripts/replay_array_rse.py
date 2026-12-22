#!/usr/bin/env python3
"""Archive and replay a completed initialization-proof corpus on its exact binary."""
import argparse
import gzip
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import tarfile

from array_evidence import validate_array_replay


def sha(data):
    return hashlib.sha256(data).hexdigest()


def replay(campaign_path, prefix):
    name = campaign_path.stem.removeprefix('fuzz-')
    campaign = json.loads(campaign_path.read_text())
    if not name.startswith('arrayrse-') or campaign['returncode'] != 0:
        raise ValueError('requires a completed arrayrse campaign')
    binary = Path(campaign['command'][0])
    corpus = Path(campaign['command'][1])
    if binary != Path('build/fuzz/fuzz_arrayrse') or corpus != Path('build/corpus-' + name):
        raise ValueError('unexpected binary or corpus location')
    if sha(binary.read_bytes()) != campaign['binary_sha256']:
        raise ValueError('must replay the exact campaign binary')
    for p, expected in campaign['source_sha256'].items():
        if sha(Path(p).read_bytes()) != expected:
            raise ValueError(f'changed source: {p}')
    directory = Path('build/arrayrse-corpus-replay')
    archive_path = Path(str(prefix) + '.tar.gz')
    log_path = Path(str(prefix) + '-replay.log.gz')
    record_path = Path(str(prefix) + '-replay.json')
    if not prefix.parent.is_dir():
        raise ValueError('output prefix parent must exist')
    if directory.exists() or any(p.exists() for p in (archive_path, log_path, record_path)):
        raise ValueError('refusing to overwrite an existing replay')
    directory.mkdir()
    payload = io.BytesIO()
    with tarfile.open(fileobj=payload, mode='w') as tar:
        for p in sorted(corpus.iterdir()):
            content = p.read_bytes()
            if not p.is_file() or not 0 < len(content) <= 8:
                raise ValueError('invalid corpus input')
            # Do not extract untrusted archive member paths.
            (directory / p.name).write_bytes(content)
            info = tarfile.TarInfo(p.name)
            info.size = len(content)
            tar.addfile(info, io.BytesIO(content))
    archive = gzip.compress(payload.getvalue(), mtime=0)
    command = [str(binary), str(directory), '-runs=0', '-max_len=8',
               '-timeout=10', '-print_final_stats=1']
    env = dict(os.environ, ASAN_OPTIONS=campaign['asan'], UBSAN_OPTIONS=campaign['ubsan'])
    result = subprocess.run(command, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, timeout=120)
    log = result.stdout.replace(os.fsencode(Path.cwd()) + b'/', b'./')
    count = re.findall(rb'^stat::number_of_executed_units:\s*(\d+)$', log, re.M)
    record = dict(schema=1, campaign=name,
                  compiler_revision=campaign['compiler_revision'], binary_sha256=campaign['binary_sha256'],
                  archive_sha256=sha(archive), log_sha256=sha(log), command=command,
                  returncode=result.returncode, corpus_files=len(list(directory.iterdir())),
                  executions=int(count[0]) if len(count) == 1 else None,
                  asan=campaign['asan'], ubsan=campaign['ubsan'], included_in_campaign_totals=False)
    if result.returncode:
        (directory / 'failed-replay.log').write_bytes(log)
        raise RuntimeError('corpus replay failed; see private failed-replay.log')
    files, executions = validate_array_replay(campaign, record, archive, log, kind='arrayrse')
    archive_path.write_bytes(archive)
    log_path.write_bytes(gzip.compress(log, mtime=0))
    record_path.write_text(json.dumps(record, indent=2) + '\n')
    print(f'PASS {files} saved inputs, {executions} replay executions excluded from campaign totals')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('campaign', type=Path)
    p.add_argument('--output-prefix', type=Path, default=Path('metrics/verification/array-rse-corpus'))
    args = p.parse_args()
    replay(args.campaign, args.output_prefix)
