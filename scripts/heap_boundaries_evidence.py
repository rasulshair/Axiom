"""Validate unique threshold/ownership sources and the native heap audit."""
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from heap_boundaries import cases
from ir_constants import ROUTES


def sha(data):
    return hashlib.sha256(data).hexdigest()


def need(ok,message):
    if not ok:
        raise ValueError('heap boundary evidence: '+message)


def expected(routes):
    rows=[]
    for name,text,want in cases():
        digest=sha(text.encode())
        for level in ('-O0','-O3'):
            for route in routes:
                row=dict(case=name,source_sha256=digest,level=level,route=route,
                         kind='native',status=want[0],stdout=want[1],stderr='')
                rows.append(row)
                if route in ('reference','direct','graph','graph-both'):
                    rows.append(dict(row,kind='allocation-audit',stderr=want[2]))
    return rows


def validate(record,detail,root=ROOT):
    need(record.get('schema')==1 and record.get('accepted')==
         'd0daefdde1502682b19a494c4e697a227745a6b8' and
         re.fullmatch(r'[0-9a-f]{40}',record.get('candidate','')) and
         record.get('test_sha256')==sha((root/'tests/heap_boundaries.py').read_bytes()) and
         record.get('observer_sha256')==sha((root/'tests/heap_boundary_audit.c').read_bytes()) and
         all(re.fullmatch(r'[0-9a-f]{64}',record.get(k,'')) for k in
             ('reference_sha256','compiler_sha256')), 'provenance')
    routes=[n for n,_ in ROUTES]
    want=expected(['reference',*routes])
    need(record.get('rows')==want,'wrong source, route, output or allocation trace')
    names={n for n,_,_ in cases()}
    live=[]
    for line in detail.splitlines():
        if line.startswith('{"case":'):
            row=json.loads(line)
            if row.get('case') in names and 'kind' in row and 'source_sha256' in row:
                live.append(row)
    need(live==expected(routes),'missing, duplicate or inconsistent live release results')
    audits=sum(r['kind']=='allocation-audit' for r in want)
    return len(names),len(want)-audits,audits
