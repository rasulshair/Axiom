"""Validate the O2 composition archive without accepting O3 or fabricated route labels."""
from datetime import datetime
import gzip
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tests'))
from ir_array_rse_composed_o2 import (ACCEPTED, REJECTIONS, ROUTES, SENTINEL, SOURCES,
                                      digest, file_hash, proof, inputs)

PROVENANCE = 'ubuntu-20261231-rse-o2-provenance.json'
BUILD_LOG = 'ubuntu-20261231-rse-o2-builds.log.gz'
ARCHIVE = 'array-rse-composed-o2.json.gz'


def need(ok, message):
    if not ok:
        raise ValueError('O2 composed RSE: ' + message)


def sha(value, n=64):
    return isinstance(value, str) and bool(re.fullmatch(f'[0-9a-f]{{{n}}}', value))


def validate(data, root=ROOT, detail=None):
    root = Path(root)
    base = root / 'metrics/verification'
    p_file = base / PROVENANCE
    p = json.loads(p_file.read_text())
    log = gzip.decompress((base / BUILD_LOG).read_bytes()).decode()
    # Source snapshots built independently, test-disabled; the candidate's
    # published tree must equal the exact recovered tree that was built.
    need(data.get('schema') == 1 and datetime.fromisoformat(data['utc']).utcoffset() is not None
         and data.get('provenance') == p and data.get('provenance_sha256') == file_hash(p_file)
         and p.get('schema') == 1 and p['reference_revision'] == ACCEPTED
         and p['candidate_tree'] == p['build_candidate_tree']
         and all(sha(p[key], 40) for key in ('reference_tree', 'candidate_revision',
                                             'candidate_tree', 'build_candidate_revision'))
         and p['build_log_sha256'] == digest(log), 'build provenance')
    lines = set(log.splitlines())
    for role, folder in (('reference', 'reference-v1'), ('candidate', 'candidate-dec31')):
        prefix = f'/work/evidence/dec31-{folder}-install/bin/'
        need(f'===== {folder} =====' in lines and
             all(sha(p[key]) and f'{p[key]}  {prefix}{name}' in lines
                 for key, name in ((role + '_sha256', 'axc'), (role + '_runtime_sha256', 'libaxiom_rt.a'))),
             'installation fingerprints')
    need('18.1.' in data['compiler_version'] and '18.1.' in data['reference_version']
         and data['sources'] == {name:file_hash(root / name) for name in SOURCES}, 'source provenance')

    expected = inputs()
    rows = data['rows']
    need([row['name'] for row in rows] == list(expected), 'case inventory')
    runs = traps = 0
    for row in rows:
        source, removed, result = expected[row['name']]
        need(row['source_sha256'] == digest(source) and row['removed'] == removed, 'case identity')
        need(all(isinstance(row[key], str) and 'fn main -> i64' in row[key] and
                 row[key + '_sha256'] == digest(row[key]) for key in ('before', 'after')),
             'graph fingerprint')
        need(proof(row['before'], row['after'], removed), 'store/check inventory')
        need([obs['route'] for obs in row['observations']] == list(ROUTES), 'route inventory')
        for obs in row['observations']:
            route = obs['route']
            need(obs['flags'] == ROUTES[route], 'O2 route flags')
            need(type(obs['result'][0]) is int and tuple(obs['result']) == result
                 and sha(obs['binary_sha256']), 'native oracle')
            if route in ('without_rse', 'with_rse'):
                raw = obs['raw_ir']
                need(isinstance(raw, str) and obs['ir_sha256'] == digest(raw) and
                     re.search(r'^define .*@main\(', raw, re.M) and '@ax_team_run(' not in raw,
                     'LLVM fingerprint')
            else:
                need('raw_ir' not in obs and 'ir_sha256' not in obs, 'route inventory')
            runs += 1
            traps += result[0] == 2

    rejects = data['rejections']
    need([row['name'] for row in rejects] == list(REJECTIONS), 'rejection inventory')
    for row in rejects:
        flags, diagnostic = REJECTIONS[row['name']]
        need(row['flags'] == flags and type(row['result'][0]) is int and
             row['result'] == [1, '', f'axc: {diagnostic}\n'] and
             row['destination_sha256'] == digest(SENTINEL), 'rejection contract')
    if detail is not None:
        actual = re.findall(r'^PASS (\S+) O2 composed proof, preserved checks and exact native outputs$', detail, re.M)
        need(actual == list(expected) and detail.splitlines().count(
            'PASS composed O2 boundary rejections and existing output preservation') == 1, 'live O2 results')
    return len(rows), runs, traps, len(rejects)
