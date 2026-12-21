"""Validate located remarks against the actual matched executable cohort."""
import hashlib
import json
from pathlib import Path
import re

from boundary_bench import digest, parse_output
from saxpy_location_study import LENGTHS, SOURCE_FILES, classify
from saxpy_runtime_control import CASES, VARIANTS, expected, modes, organize_ir, source

REVISION = '11ff773845a68b4df16438fb8f9af353b7c96f3c'
RUNTIME_SHA256 = 'd87bce7c81d8b44200deb28d2df1bf833811f1dc289650ba5c4fd36572dab97f'


def need(condition, detail):
    if not condition:
        raise ValueError('SAXPY source locations: '+detail)


def validate(data, root=Path('.')):
    timings_path=root/'metrics/verification/saxpy-runtime-control.json'
    timings=json.loads(timings_path.read_bytes())
    need(type(data.get('schema')) is int and data['schema']==1
         and data.get('revision')==REVISION and data.get('runtime_sha256')==RUNTIME_SHA256
         and data.get('timings_sha256')==digest(timings_path.read_bytes())
         and data.get('baseline_compiler_sha256')==timings['cohorts']['constant']['compiler_sha256']
         and re.fullmatch(r'[0-9a-f]{64}',data.get('compiler_sha256',''))
         and data.get('compiler_sha256')!=data.get('baseline_compiler_sha256')
         and data.get('sources')=={p:digest((root/p).read_bytes()) for p in SOURCE_FILES},
         'record and runtime provenance')
    inventory=[(n,v,m) for n in LENGTHS for v in VARIANTS for m in modes(v) if m!='cpp']
    rows=data.get('rows',[])
    need([(r.get('n'),r.get('variant'),r.get('mode')) for r in rows]==inventory,'inventory')
    for row,(n,v,m) in zip(rows,inventory):
        repeats=dict(CASES)[n]
        prior=next(r for r in timings['cohorts'][v]['cases'] if r['n']==n)
        program=source(n,repeats,v)
        need(row.get('flags')==modes(v)[m] and row.get('source_sha256')==prior['source_sha256']
             ==digest(program.encode()),'source and mode')
        need(row.get('same_timed_binary') is True and row.get('binary_sha256')==
             row.get('prior_binary_sha256')==row.get('baseline_binary_sha256')==prior['binaries'][m],
             'exact timed binary')
        for artifact in ('llvm','asm','output'):
            body=row.get(artifact)
            need(isinstance(body,str) and body and row.get(artifact+'_sha256')==digest(body.encode()),
                 'raw '+artifact)
        need(row['llvm_sha256']==row.get('baseline_ir_sha256') and
             row['asm_sha256']==row.get('baseline_asm_sha256'),'baseline compiler artifacts')
        parse_output(row['output'].encode(),expected(n,repeats))
        need(row.get('static_counts')==organize_ir(row['llvm'],m,v),'timed textual counts')
        need(row.get('whole_module_counts')==dict(
            scalar_fadd=len(re.findall(r'\bfadd double ',row['llvm'])),
            vector_fadd=len(re.findall(r'\bfadd <\d+ x double>',row['llvm']))),'module counts')
        entries=row.get('remarks',[])
        need(entries==classify('\n'.join(e['text'] for e in entries),program),'source classification')
        need(any(e['region']=='initialization' and ' Vectorized:' in e['text'] for e in entries),
             'initialization location')
        marker=' Vectorized:' if 'late' in m else ' CantReorderFPOps:'
        need(any(e['region']=='kernel' and marker in e['text'] for e in entries),'kernel location')
    return rows
