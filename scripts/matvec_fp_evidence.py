"""Validate archived order-sensitive rectangular matrix-vector outputs."""
from pathlib import Path
import hashlib
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from ir_matvec_fp import CASES,MODES,canonical,model,source

ACCEPTED='d0daefdde1502682b19a494c4e697a227745a6b8'


def need(condition, detail):
    if not condition:
        raise ValueError('rectangular f64 evidence: '+detail)


def validate(record):
    need(type(record.get('schema')) is int and record['schema']==1 and record.get('utc')
         and record.get('accepted')==ACCEPTED,'provenance')
    for key,width in (('revision',40),('compiler_sha256',64),('reference_sha256',64)):
        need(isinstance(record.get(key),str) and re.fullmatch(r'[0-9a-f]{'+str(width)+'}',record[key]),key)
    need(record.get('generator_sha256')==hashlib.sha256((ROOT/'tests/ir_matvec_fp.py').read_bytes()).hexdigest(),
         'generator source')
    cases=record['cases']
    expected=[(*c,column) for c in CASES for column in (False,True)]
    need(len(cases)==len(expected),'case count')
    modes={**MODES,'accepted-o0':['-O0']}
    observations=0
    for row,(rows,cols,pattern,column) in zip(cases,expected):
        need((row.get('rows'),row.get('cols'),row.get('pattern'),row.get('column'))==(rows,cols,pattern,column)
             and type(row['column']) is bool,'case identity or order')
        need(row.get('source_sha256')==hashlib.sha256(source(rows,cols,pattern,column).encode()).hexdigest(),
             'case source')
        want=canonical(model(rows,cols,pattern))
        need(row.get('expected')==want,'independent oracle')
        need(set(row.get('modes',{}))==set(modes),'mode inventory')
        for name,flags in modes.items():
            observed=row['modes'][name]
            need(observed.get('flags')==flags and type(observed.get('returncode')) is int
                 and observed['returncode']==0 and observed.get('stderr')=='','native disposition')
            try:
                values=canonical(float(s) for s in observed['stdout'].splitlines())
            except (KeyError,AttributeError,ValueError) as e:
                raise ValueError('rectangular f64 evidence: malformed output') from e
            need(values==want,'native f64 output')
            observations+=1
    return len(cases),observations
