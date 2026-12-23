"""Capture and validate the native replacement permission regression."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = '6a01cf70270391ef2e68cf4abd27fa905490b9b1'
RED = "AssertionError: ((), '0o22', '0o700', '0o755', '0o700')"
PASS = 'Native executable mode, umask, graph/direct routes and replacement PASS'
ROUTES = ("('direct',)", "('--via-ir',)")
MODES = (0o700, 0o600, 0o750, 0o640, 0o755, 0o711)
ROW = re.compile(r"(\('[^']+',\)) umask=([0-7]{3}) previous=([0-7]{3}) "
                 r"fresh=([0-7]{3}) replacement=([0-7]{3}) PASS")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def need(condition, message):
    if not condition:
        raise ValueError('native mode regression: ' + message)


def validate(record, detail, root=ROOT):
    need(record.get('schema') == 1 and record.get('baseline') == BASE and
         record.get('test_sha256') == digest(root/'tests/native_mode.py'), 'provenance')
    red, green = record['baseline_run'], record['candidate_run']
    need(all(re.fullmatch(r'[0-9a-f]{64}', row.get('compiler_sha256', ''))
             for row in (red, green)) and
         red['compiler_sha256'] != green['compiler_sha256'], 'compiler identity')
    need(red['returncode'] == 1 and red['stdout'] == '' and
         red['stderr'].rstrip().endswith(RED), 'missing real baseline broadening')
    need(green['returncode'] == 0 and green['stderr'] == '', 'candidate disposition')
    lines = green['stdout'].splitlines()
    expected = [(route, mask, old) for route in ROUTES for mask in (0o022, 0o077)
                for old in MODES]
    need(len(lines) == len(expected) + 1 and lines[-1] == PASS, 'observation inventory')
    fresh_modes = {}
    for line, (route, mask, old) in zip(lines[:-1], expected, strict=True):
        match = ROW.fullmatch(line)
        need(match is not None, 'invalid observation')
        label, raw_mask, raw_old, raw_fresh, raw_new = match.groups()
        actual_mask, actual_old, fresh, new = (int(v, 8) for v in
                                                (raw_mask, raw_old, raw_fresh, raw_new))
        need((label, actual_mask, actual_old) == (route, mask, old), 'observation ordering')
        need(fresh & 0o100 and not (fresh & mask) and
             fresh_modes.setdefault(mask, fresh) == fresh, 'fresh mode or umask')
        need(new == fresh & (0o700 | (old & 0o077)), 'replacement permission ceiling')
    # The saved release suite must have executed the same checks, not only
    # the separately captured candidate invocation.
    actual = detail.splitlines()
    need(all(actual.count(line) == 1 for line in lines), 'missing or duplicate release execution')
    return len(expected)


def collect(baseline, candidate):
    result = dict(schema=1, baseline=BASE, test_sha256=digest(ROOT/'tests/native_mode.py'))
    for label, executable in [('baseline_run', baseline), ('candidate_run', candidate)]:
        run = subprocess.run([sys.executable, 'tests/native_mode.py', executable.resolve()],
                             cwd=ROOT, capture_output=True, text=True, timeout=180)
        result[label] = dict(compiler_sha256=digest(executable), returncode=run.returncode,
                             stdout=run.stdout, stderr=run.stderr.replace(str(ROOT), '.'))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline', type=Path)
    parser.add_argument('candidate', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error('choose an unused output path')
    record = collect(args.baseline, args.candidate)
    # Validate the collected observations now; report replay checks a separate
    # real full release run once the matrix has completed.
    validate(record, record['candidate_run']['stdout'])
    args.output.write_text(json.dumps(record, indent=2)+'\n')
