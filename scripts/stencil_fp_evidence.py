"""Verify archived step-wise precision-sensitive stencil observations."""
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from ir_stencil_fp import ACCEPTED, CASES, MODES, SOURCES, canonical, digest, model, source


def need(ok,message):
    if not ok:raise ValueError('precision stencil evidence: '+message)


def validate(record,root=ROOT):
    need(type(record.get('schema')) is int and record['schema']==1
         and record.get('accepted')==ACCEPTED
         and isinstance(record.get('utc'),str) and record['utc'].endswith('+00:00'),'provenance')
    for key,n in (('revision',40),('compiler_sha256',64),('reference_sha256',64)):
        need(isinstance(record.get(key),str) and re.fullmatch(f'[0-9a-f]{{{n}}}',record[key]),key)
    need(record.get('sources')=={p:digest((root/p).read_bytes()) for p in SOURCES},'source inventory')
    cases=record.get('cases',[])
    need([(c.get('h'),c.get('w'),c.get('pattern'),c.get('steps')) for c in cases]==list(CASES),'case inventory')
    modes={**MODES,'accepted-o0':['-O0']}
    count=0
    for c,case in zip(cases,CASES):
        need(c.get('source_sha256')==digest(source(*case).encode()),'case source')
        want=canonical(model(*case))
        need(c.get('expected')==want,'independent oracle')
        observations=c.get('modes',{})
        need(set(observations)==set(modes),'mode inventory')
        for name,flags in modes.items():
            r=observations[name]
            need(r.get('flags')==flags and type(r.get('returncode')) is int and
                 r['returncode']==0 and r.get('stderr')=='','native disposition')
            try:actual=canonical(float(x) for x in r['stdout'].splitlines())
            except (KeyError,AttributeError,ValueError) as e:
                raise ValueError('precision stencil evidence: malformed output') from e
            need(actual==want,'native f64 output')
            count+=1
    return len(cases),count
