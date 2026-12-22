"""Validate the recorded named-artifact regression and its release execution."""
import hashlib
from pathlib import Path
import re

PASS = 'Named artifacts: write failure isolation, replacement, symlink and FIFO safety, stdout PASS'


def validate(record, detail, root=Path('.')):
    def need(ok, reason):
        if not ok:
            raise ValueError('named artifact evidence: '+reason)

    def sha(value):
        return isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value) is not None

    need(isinstance(record, dict) and type(record.get('schema')) is int and
         record['schema'] == 1 and
         record.get('baseline_revision') == '995c048ed800a8650793b898835bf0592a2048ac',
         'provenance')
    need(sha(record.get('backend_sha256')) and record.get('test_sha256') ==
         hashlib.sha256((root/'tests/artifact_output.py').read_bytes()).hexdigest(), 'source identity')
    before, after = record.get('baseline_run'), record.get('candidate_run')
    need(all(isinstance(r, dict) and sha(r.get('compiler_sha256')) and
             type(r.get('returncode')) is int for r in (before, after)), 'compiler identity')
    need(before['compiler_sha256'] != after['compiler_sha256'] and before['returncode'] == 1 and
         before.get('stdout') == '' and isinstance(before.get('stderr'), str) and
         before['stderr'].rstrip().endswith('AssertionError: failed emission damaged output'),
         'red run')
    need(after['returncode'] == 0 and after.get('stdout') == PASS+'\n' and
         after.get('stderr') == '' and detail.splitlines().count(PASS) == 1, 'green run')
    expected = [(mode, compiler, scenario)
                for mode in ('--emit-llvm', '--emit-asm', '-c')
                for compiler in ('baseline', 'candidate')
                for scenario in ('file-size-limit', 'symlink', 'fifo', 'private-permissions')]
    rows = record.get('observations')
    need(isinstance(rows, list) and all(isinstance(r, dict) for r in rows) and
         [(r.get('mode'), r.get('compiler'), r.get('scenario')) for r in rows] == expected,
         'scenario inventory')
    for r in rows:
        candidate = r['compiler'] == 'candidate'
        scenario = r['scenario']
        need(type(r.get('preserved')) is bool, 'preservation state')
        if scenario == 'fifo':
            need(type(r.get('timed_out')) is bool and r['timed_out'] != candidate and
                 r['preserved'], 'FIFO result')
            if not candidate:
                need(r.get('timeout_seconds') == 2 and 'returncode' not in r,
                     'interrupted FIFO result')
                continue
        elif scenario == 'private-permissions':
            need(r['preserved'] and r.get('mode_before') == r.get('mode_after') == 0o600,
                 'private output permissions')
        else:
            need(r['preserved'] == candidate, 'output preservation result')
        need(type(r.get('returncode')) is int and r['returncode'] == (0 if scenario in ('symlink', 'private-permissions') else 1)
             and r.get('stdout') == '' and isinstance(r.get('stderr'), str), 'native disposition')
        if scenario == 'symlink':
            need(type(r.get('symlink')) is bool and r['symlink'] != candidate and
                 r['stderr'] == '', 'symlink result')
        elif scenario == 'file-size-limit':
            need('cannot write output' in r['stderr'], 'write failure diagnostic')
        elif scenario == 'fifo':
            need('output must be a regular file' in r['stderr'], 'FIFO diagnostic')
        else:
            need(r['stderr'] == '', 'private output diagnostics')
    return len(rows)


def validate_replay(replay, regression, root=Path('.')):
    """Check exact artifact bytes and successful example outputs across both routes."""
    def need(ok, reason):
        if not ok:
            raise ValueError('named artifact replay: '+reason)

    need(isinstance(replay, dict) and type(replay.get('schema')) is int and
         replay['schema'] == 1 and
         replay.get('baseline_revision') == regression['baseline_revision'] and
         replay.get('baseline_compiler_sha256') == regression['baseline_run']['compiler_sha256'] and
         replay.get('candidate_compiler_sha256') == regression['candidate_run']['compiler_sha256'] and
         replay.get('backend_sha256') == regression['backend_sha256'], 'provenance')
    expected = [(f'examples/{example}.ax', opt, route, mode)
                for example in ('mean', 'fit', 'matvec')
                for opt in ('-O0', '-O3')
                for route in ([], ['--via-ir'], ['--via-ir', '--ir-array-rse'])
                for mode in ('--emit-llvm', '--emit-asm', '-c', 'native')]
    rows = replay.get('observations')
    need(isinstance(rows, list) and all(isinstance(row, dict) for row in rows) and
         [(row.get('source'), row.get('optimization'), row.get('route'), row.get('mode'))
          for row in rows] == expected, 'case inventory')
    for row in rows:
        source = root/row['source']
        need(row.get('source_sha256') == hashlib.sha256(source.read_bytes()).hexdigest(),
             'source identity')
        old, new = row.get('baseline'), row.get('candidate')
        need(isinstance(old, dict) and old == new and
             isinstance(old.get('sha256'), str) and re.fullmatch('[0-9a-f]{64}', old['sha256']) and
             type(old.get('bytes')) is int and old['bytes'] > 0 and
             old.get('stdout') == old.get('stderr') == '', 'artifact identity')
        if row['mode'] == 'native':
            need(old.get('program_stdout') == source.with_suffix('.out').read_text() and
                 old.get('program_stderr') == '', 'native output')
    return len(rows)
