"""Require both matched initialization variants, full oracles and raw codegen."""
from pathlib import Path

from boundary_bench import digest
from boundary_hyperfine_evidence import validate_cohort
from saxpy_runtime_control import CASES, SOURCES, VARIANTS, expected, modes, order, organize_ir, source, variant_order


def need(condition, detail):
    if not condition:
        raise ValueError('SAXPY runtime control: ' + detail)


def validate(data, codegen, root=Path('.')):
    need(type(data.get('schema')) is int and data['schema']==1, 'schema')
    cohorts=data.get('cohorts',{})
    need(list(cohorts)==list(VARIANTS), 'variant inventory')
    need(data.get('run_order')==[[n,v] for ordinal,(n,_) in enumerate(CASES) for v in variant_order(ordinal)],
         'variant interleaving')
    rows={}
    # One recording, one compiler pair, shared host and runner provenance.
    before,after=(cohorts[v] for v in VARIANTS)
    for key in ('schema','utc','revision','accepted','compiler_sha256','reference_sha256','sources','host',
                'capture_source','capture_sha256','rounds','warmups'):
        need(key in before and before[key]==after.get(key), 'mismatched cohort provenance: '+key)
    for v in VARIANTS:
        rows[v]=validate_cohort(cohorts[v],root,CASES,modes(v),SOURCES,
            lambda n,repeats:source(n,repeats,v),expected,lambda ordinal:order(ordinal,v),
            '',require_matching_binary=True)
    pairs=[(n,v,m) for ordinal,(n,_) in enumerate(CASES) if n in (32,2048)
           for v in variant_order(ordinal) for m in modes(v)]
    need(isinstance(codegen,list) and [(x.get('n'),x.get('variant'),x.get('mode')) for x in codegen]==pairs,
         'codegen inventory')
    counts=[]
    for row,(n,v,m) in zip(codegen,pairs):
        r=dict(CASES)[n]
        need(row.get('source_sha256')==digest(source(n,r,v).encode()), 'codegen source')
        for key in ('llvm','asm','remarks'):
            body=row.get(key)
            need(isinstance(body,str) and row.get(key+'_sha256')==digest(body.encode()), key+' hash')
        need(row['llvm'] and row['asm'], 'missing generated code')
        need(row.get('counts')==organize_ir(row['llvm'],m,v), 'static IR counts')
        counts.append(dict(n=n,variant=v,mode=m,**row['counts']))
    return rows,counts
