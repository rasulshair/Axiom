"""Check the recorded red/green native-link regression; never rerun a historical binary."""
import hashlib
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
FAILURE = 'AssertionError: failed native link deleted existing output'
PASS = 'Native link failure isolation, output preservation and replacement PASS'


def validate(record, detail, root=ROOT):
    if not isinstance(record, dict):
        raise ValueError('native link regression: wrong record')
    before = record.get('baseline_run', {})
    after = record.get('candidate_run', {})
    valid = (
        type(record.get('schema')) is int and record['schema'] == 1
        and record.get('baseline') == 'b98ae103d1b7b5743666ba5612ed0768c1317886'
        and record.get('test_sha256') == hashlib.sha256(
            (root / 'tests/native_link.py').read_bytes()).hexdigest()
        and isinstance(before, dict) and isinstance(after, dict)
        and all(isinstance(run.get('compiler_sha256'), str)
                and re.fullmatch('[0-9a-f]{64}', run['compiler_sha256'])
                for run in (before, after))
        and before['compiler_sha256'] != after['compiler_sha256']
        and type(before.get('returncode')) is int and before['returncode'] == 1
        and before.get('stdout') == ''
        and isinstance(before.get('stderr'), str)
        and before['stderr'].rstrip().endswith(FAILURE)
        and type(after.get('returncode')) is int and after['returncode'] == 0
        and after.get('stdout') == PASS + '\n' and after.get('stderr') == ''
        and detail.splitlines().count(PASS) == 1
    )
    if not valid:
        raise ValueError('native link regression: inconsistent evidence')


def validate_binary(record, regression, root=ROOT):
    """Require exact input/output identity in the six recorded artifact pairs."""
    import sys
    sys.path.insert(0, str(root / 'bench'))
    from boundary_bench import source, expected
    modes = {
        'direct': ['-O3', '-march=native', '--unchecked'],
        'graph': ['-O3', '-march=native', '--unchecked', '--via-ir',
                  '--ir-cprop', '--ir-dse'],
    }
    identities = [(n, repeats, mode) for n, repeats in
                  ((8, 8192), (32, 2048), (2048, 128)) for mode in modes]
    if not (
        isinstance(record, dict) and type(record.get('schema')) is int
        and record['schema'] == 1
        and record.get('baseline_sha256') == regression['baseline_run']['compiler_sha256']
        and record.get('candidate_sha256') == regression['candidate_run']['compiler_sha256']
        and isinstance(record.get('results'), list)
        and len(record['results']) == len(identities)
    ):
        raise ValueError('native link binary replay: wrong provenance')
    for row, (n, repeats, mode) in zip(record['results'], identities):
        if not isinstance(row, dict):
            raise ValueError('native link binary replay: wrong row')
        old, new = row.get('baseline'), row.get('candidate')
        if not (
            (row.get('length'), row.get('repetitions'), row.get('mode')) == (n, repeats, mode)
            and row.get('flags') == modes[mode]
            and row.get('source_sha256') == hashlib.sha256(source(n, repeats).encode()).hexdigest()
            and isinstance(old, dict) and old == new
            and isinstance(old.get('sha256'), str)
            and re.fullmatch('[0-9a-f]{64}', old['sha256'])
            and old.get('output_sha256') == hashlib.sha256(expected(n, repeats)).hexdigest()
        ):
            raise ValueError('native link binary replay: inconsistent artifact pair')
