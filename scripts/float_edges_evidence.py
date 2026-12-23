"""Validate exact binary64 boundary observations against distinct source cases."""
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tests'))
from float_edges import cases
from ir_constants import ROUTES

LEVELS = ('-O0', '-O1', '-O2', '-O3')
CURRENT = [name for name, _ in ROUTES] + ['direct-unfolded']
ALL = ['reference'] + CURRENT


def need(ok, what):
    if not ok:
        raise ValueError('float edge evidence: '+what)


def expected(routes):
    return [dict(case=name, source_sha256=hashlib.sha256(source.encode()).hexdigest(),
                 level=level, route=route, status=0, stdout=answer, stderr='')
            for name, source, answer in cases() for level in LEVELS for route in routes]


def validate(record, detail, root=ROOT):
    need(record.get('schema') == 1 and
         record.get('accepted') == 'd0daefdde1502682b19a494c4e697a227745a6b8' and
         record.get('candidate') == 'd30830cffd4601ab8cc975a77f221c6b9e588b86' and
         record.get('test_sha256') == hashlib.sha256((root/'tests/float_edges.py').read_bytes()).hexdigest() and
         all(isinstance(record.get(k),str) and re.fullmatch(r'[0-9a-f]{64}',record[k]) for k in
             ('reference_sha256','compiler_sha256')), 'provenance')
    rows = record.get('rows')
    want = expected(ALL)
    need(isinstance(rows,list) and len(rows)==len(want), 'observation inventory')
    need(all(isinstance(r,dict) and type(r.get('status')) is int and r==w
             for r,w in zip(rows,want,strict=True)), 'wrong source, route or exact result')
    # The archive compares the accepted compiler. The live release gate runs
    # each current route. Require every actual row, not only a saved success.
    names={name for name,_,_ in cases()}
    actual=[]
    for line in detail.splitlines():
        if not line.startswith('{"case":'):
            continue
        row=json.loads(line)
        if row.get('case') in names and 'source_sha256' in row and 'route' in row:
            actual.append(row)
    need(actual==expected(CURRENT), 'missing, duplicate or inconsistent live release results')
    return len(names), len(rows)
