"""Verify archived reference and live counted-range observations."""
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tests'))
from range_bounds import cases
from ir_constants import ROUTES

CURRENT = [name for name, _ in ROUTES] + ['direct-unfolded']
ALL = ['reference'] + CURRENT
REFERENCE = 'd0daefdde1502682b19a494c4e697a227745a6b8'
CANDIDATE = '335af5c861ccd492dab78af153d3ee6e44ff3a23'
REFERENCE_BINARY = '8559f76c91984e585401f1ea33890514897ab3002215d2ee9b84eb20682c3c05'
CANDIDATE_BINARY = '26639f52c785d7ec3e2bd062569bb09af4d7f405488f713baa035d0067e3816f'


def expected(routes):
    return [dict(kind='range-bounds', case=name,
                 source_sha256=hashlib.sha256(source.encode()).hexdigest(),
                 level=level, route=route, status=result[0], stdout=result[1], stderr=result[2])
            for name, source, result in cases() for level in ('-O0', '-O3')
            for route in routes]


def need(ok, reason):
    if not ok:
        raise ValueError('range bounds evidence: '+reason)


def exact(rows, want):
    return (isinstance(rows, list) and len(rows) == len(want) and
            all(isinstance(row, dict) and type(row.get('status')) is int and row == result
                for row, result in zip(rows, want, strict=True)))


def validate(record, detail, root=ROOT):
    need(type(record.get('schema')) is int and record['schema'] == 1 and
         record.get('accepted') == REFERENCE and record.get('candidate') == CANDIDATE and
         record.get('reference_sha256') == REFERENCE_BINARY and
         record.get('compiler_sha256') == CANDIDATE_BINARY and
         record.get('test_sha256') == hashlib.sha256((root/'tests/range_bounds.py').read_bytes()).hexdigest(),
         'wrong provenance')
    rows = record.get('rows')
    need(exact(rows, expected(ALL)), 'wrong archived source, route or exact result')
    live = [json.loads(line) for line in detail.splitlines()
            if line.startswith('{"kind": "range-bounds"')]
    need(exact(live, expected(CURRENT)), 'missing, duplicated or inconsistent live results')
    return len(list(cases())), len(rows)
