"""Validate bounded, real source-path probes and the release regression."""
import hashlib
from pathlib import Path
import re

PASS = 'Source input: ordinary and symlinked files pass; special and missing paths fail without emission PASS'
PATHS = ('source.ax', 'alias', 'directory', 'fifo', 'fifo link', 'missing.ax', 'missing link')
MODES = (['--check'], ['--dump-ast'], ['--emit-llvm', '-o', 'existing.ll'])
SOURCE = '//'+('x'*33000)+'\nfn main()->i64 { print(42); return 0; }\n'
EMPTY = hashlib.sha256(b'').hexdigest()
SENTINEL = hashlib.sha256(b'prior artifact\n').hexdigest()


def validate(record, detail, root=Path('.')):
    def need(ok, reason):
        if not ok:
            raise ValueError('source path evidence: '+reason)

    def digest(value):
        return isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value) is not None

    need(isinstance(record, dict) and type(record.get('schema')) is int and
         record['schema'] == 1 and isinstance(record.get('baseline_revision'), str) and
         re.fullmatch('[0-9a-f]{40}', record['baseline_revision']) is not None and
         record.get('test_sha256') == hashlib.sha256((root/'tests/input_path.py').read_bytes()).hexdigest() and
         digest(record.get('baseline_driver_sha256')) and
         digest(record.get('candidate_driver_sha256')) and
         record['baseline_driver_sha256'] != record['candidate_driver_sha256'],
         'source identity')
    old, new = record.get('baseline_run'), record.get('candidate_run')
    need(all(isinstance(run, dict) and digest(run.get('binary_sha256')) and
             type(run.get('returncode')) is int for run in (old, new)) and
         old['binary_sha256'] != new['binary_sha256'], 'compiler identity')
    need(old['returncode'] == 1 and old.get('stdout') == '' and
         isinstance(old.get('stderr'), str) and old['stderr'].rstrip().endswith(
             'AssertionError: compiler blocked on nonregular source: no writer'), 'red run')
    need(new['returncode'] == 0 and new.get('stdout') == PASS+'\n' and
         new.get('stderr') == '' and detail.splitlines().count(PASS) == 1, 'green run')
    rows = record.get('observations')
    expected = [(label, path, mode) for label in ('baseline', 'candidate')
                for path in PATHS for mode in MODES]
    need(isinstance(rows, list) and all(isinstance(row, dict) for row in rows) and
         [(row.get('compiler'), row.get('path'), row.get('args')) for row in rows] == expected,
         'case inventory')
    outcomes = {}
    for row in rows:
        label, path, mode = row['compiler'], row['path'], row['args'][0]
        valid = path in PATHS[:2]
        timed_out = label == 'baseline' and path in ('fifo', 'fifo link')
        preserved = not (valid and mode == '--emit-llvm')
        need(row.get('source_sha256') == hashlib.sha256(SOURCE.encode()).hexdigest() and
             digest(row.get('output_sha256')) and
             type(row.get('output_preserved')) is bool and row['output_preserved'] == preserved and
             (row['output_sha256'] == SENTINEL) == preserved, 'output/source preservation')
        need(type(row.get('timed_out')) is bool and row['timed_out'] == timed_out, 'timeout disposition')
        if timed_out:
            need(row.get('timeout_seconds') == 2 and 'returncode' not in row and
                 'stdout_sha256' not in row, 'interrupted run')
            continue
        need(type(row.get('returncode')) is int and row['returncode'] == (0 if valid else 1) and
             digest(row.get('stdout_sha256')) and type(row.get('stdout_bytes')) is int and
             row['stdout_bytes'] >= 0 and isinstance(row.get('stderr'), str), 'native disposition')
        if not valid:
            need(row['stdout_bytes'] == 0 and row['stdout_sha256'] == EMPTY, 'invalid input stdout')
            if path.startswith('missing'):
                need('cannot read' in row['stderr'], 'missing input diagnostic')
            elif label == 'candidate':
                need('input must be a regular file' in row['stderr'], 'special input diagnostic')
            else:
                need('Is a directory' in row['stderr'], 'baseline directory diagnostic')
        else:
            need(not row['stderr'] and
                 ((row['stdout_bytes'] > 0) == (mode == '--dump-ast')), 'valid input result')
            key = (path, mode)
            digest_pair = (row['stdout_sha256'], row['stdout_bytes'], row['output_sha256'])
            if label == 'baseline':
                outcomes[key] = digest_pair
            else:
                need(outcomes.get(key) == digest_pair, 'valid input changed')
    return len(rows), len(outcomes)
