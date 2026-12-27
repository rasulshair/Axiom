"""Validate the actual edited variance runs and independent exact oracle."""
import hashlib
import json
from pathlib import Path
import re
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from variance_example import cases
from ir_constants import ROUTES

def sha(data):
    return hashlib.sha256(data).hexdigest()

def need(ok,message):
    if not ok:
        raise ValueError('variance example evidence: '+message)

def expected(routes):
    return [dict(case=name,route=route,level=level,source_sha256=sha(text.encode()),
                 status=want[0],stdout=want[1],stderr=want[2])
            for name,text,want in cases() for level in ('-O0','-O3') for route in routes]

def validate(record,detail,root=ROOT):
    need(record.get('schema')==1 and record.get('accepted')==
         'd0daefdde1502682b19a494c4e697a227745a6b8' and
         re.fullmatch(r'[0-9a-f]{40}', record.get('candidate','')) and
         record.get('test_sha256')==sha((root/'tests/variance_example.py').read_bytes()) and
         record.get('example_sha256')==sha((root/'examples/variance.ax').read_bytes()) and
         record.get('cpp_source_sha256')==sha((root/'bench/cpp/variance_example_reference.cpp').read_bytes()) and
         all(re.fullmatch(r'[0-9a-f]{64}',record.get(k,'')) for k in
             ('reference_sha256','compiler_sha256','cpp_binary_sha256')), 'provenance')
    names={n for n,_,_ in cases()}
    routes=[n for n,_ in ROUTES]
    need(record.get('rows')==expected(['reference',*routes]),'wrong input, route or exact result')
    first=next(cases())
    cpp=record.get('cpp')
    need(cpp==dict(status=0,stdout=first[2][1],stderr='') and
         (root/'examples/variance.out').read_text()==first[2][1],'independent C++ and expected file')
    live=[]
    for line in detail.splitlines():
        if line.startswith('{"case":'):
            row=json.loads(line)
            if row.get('case') in names and 'source_sha256' in row and 'route' in row:
                live.append(row)
    need(live==expected(routes),'live release results')
    return len(names),len(record['rows'])
