"""Validate the measured stdout/path identity regression without counting failures as success."""
import hashlib
from pathlib import Path
import re

PASS = 'Stdout identity: text and seekable object streams ignore a literal dash, named input aliases remain protected PASS'
MODES = (['--emit-llvm'], ['--emit-llvm', '-o', '-'], ['--emit-asm'],
         ['--emit-asm', '-o', '-'], ['-c', '-o', '-'])
EMPTY = hashlib.sha256(b'').hexdigest()


def validate(record, detail, root=Path('.')):
    def need(ok, why):
        if not ok:
            raise ValueError('stdout identity evidence: '+why)

    def digest(v):
        return isinstance(v, str) and re.fullmatch('[0-9a-f]{64}', v) is not None

    need(isinstance(record, dict) and type(record.get('schema')) is int and record['schema'] == 1 and
         isinstance(record.get('baseline_revision'), str) and
         re.fullmatch('[0-9a-f]{40}', record['baseline_revision']) is not None and
         record.get('test_sha256') == hashlib.sha256((root/'tests/stdout_identity.py').read_bytes()).hexdigest() and
         digest(record.get('baseline_driver_sha256')) and digest(record.get('candidate_driver_sha256')) and
         record['baseline_driver_sha256'] != record['candidate_driver_sha256'], 'source identity')
    old, new = record.get('baseline_run'), record.get('candidate_run')
    need(all(isinstance(run, dict) and digest(run.get('binary_sha256')) and
             type(run.get('returncode')) is int for run in (old, new)) and
         old['binary_sha256'] != new['binary_sha256'], 'compiler identity')
    need(old['returncode'] == 1 and old.get('stdout') == '' and
         isinstance(old.get('stderr'), str) and "AssertionError: (('--emit-llvm',), 1, b'axc: input and output refer to the same file:" in old['stderr'],
         'red run')
    need(new['returncode'] == 0 and new.get('stdout') == PASS+'\n' and new.get('stderr') == '' and
         detail.splitlines().count(PASS) == 1, 'green run')
    rows = record.get('observations')
    expected = [(compiler, alias, mode) for compiler in ('baseline', 'candidate')
                for alias in (False, True) for mode in MODES]
    need(isinstance(rows, list) and all(isinstance(r, dict) for r in rows) and
         [(r.get('compiler'), r.get('dash_alias'), r.get('args')) for r in rows] == expected,
         'stream cases')
    byte_results = {}
    for row in rows:
        need(type(row['dash_alias']) is bool and row.get('source_preserved') is True and
             row.get('alias_preserved') is True and digest(row.get('stream_sha256')) and
             type(row.get('stream_bytes')) is int and row['stream_bytes'] >= 0 and
             type(row.get('returncode')) is int and isinstance(row.get('stderr'), str),
             'stream disposition')
        mode = tuple(row['args'])
        if row['compiler'] == 'baseline' and row['dash_alias']:
            need(row['returncode'] == 1 and row['stream_bytes'] == 0 and row['stream_sha256'] == EMPTY and
                 'input and output refer to the same file' in row['stderr'], 'false identity rejection')
            continue
        need(row['returncode'] == 0 and row['stream_bytes'] > 0 and
             row['stderr'] == '', 'successful stream')
        result = (row['stream_sha256'], row['stream_bytes'])
        if row['compiler'] == 'baseline':
            byte_results[mode] = result
        else:
            need(result == byte_results.get(mode), 'stream bytes changed')
    named = record.get('named_alias_observations')
    expected_named = [(compiler, mode, alias) for compiler in ('baseline','candidate')
                      for mode in ([], ['--emit-llvm'], ['--emit-asm'], ['-c'])
                      for alias in ('hardlink','symlink')]
    # Each compiler also checks executable -o - as a real named path.
    expected_named = expected_named[:8]+[('baseline', [], '-')]+expected_named[8:]+[('candidate', [], '-')]
    need(isinstance(named, list) and all(isinstance(r, dict) for r in named) and
         [(r.get('compiler'), r.get('mode'), r.get('alias')) for r in named] == expected_named,
         'named alias cases')
    for row in named:
        need(type(row.get('returncode')) is int and row['returncode'] == 1 and
             row.get('stdout') == '' and isinstance(row.get('stderr'), str) and
             'input and output refer to the same file' in row['stderr'] and row.get('source_preserved') is True,
             'named source protection')
    errors = record.get('stream_error_observations')
    need(isinstance(errors, list) and all(isinstance(r, dict) for r in errors) and
         [(r.get('compiler'), r.get('flag')) for r in errors] ==
         [(compiler, flag) for compiler in ('baseline', 'candidate') for flag in ('--emit-llvm', '--emit-asm')],
         'stream error cases')
    for row in errors:
        diagnostic = 'cannot write output' if row['compiler'] == 'candidate' else 'input and output refer to the same file'
        need(type(row.get('returncode')) is int and row['returncode'] == 1 and
             isinstance(row.get('stderr'), str) and diagnostic in row['stderr'] and
             row.get('source_preserved') is True, 'stream error diagnostic')
    return len(rows), len(named), len(errors)
