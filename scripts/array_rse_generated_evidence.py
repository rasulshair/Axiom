"""Validate generated array RSE source/graph/output observations."""
from pathlib import Path

from boundary_bench import ACCEPTED,digest
from ir_array_rse_generated import SEEDS, CLASSES, generator, split_graph
from saxpy_store_evidence import sha


def need(condition,detail):
    if not condition:
        raise ValueError('Generated array RSE: '+detail)


def validate(data,root=Path('.')):
    need(type(data.get('schema')) is int and data['schema']==1 and data.get('accepted')==ACCEPTED,
         'accepted compiler')
    need(sha(data.get('base_revision'),40),'base revision')
    for key in ('compiler_sha256','reference_sha256','runtime_sha256'):
        need(sha(data.get(key)),'binary digest')
    need(data.get('source_sha256')==digest((root/'tests/ir_array_rse_generated.py').read_bytes()),
         'generator digest')
    rows=data.get('rows',[])
    need([r.get('seed') for r in rows]==list(SEEDS),'seed inventory')
    routes=('accepted','[]',"['--via-ir']", "['--via-ir', '--ir-array-rse']",
            "['--via-ir', '--ir-cprop', '--ir-dse', '--ir-array-rse']")
    for row,seed in zip(rows,SEEDS):
        text,out,removals=generator(seed)
        need(row.get('source_sha256')==digest(text.encode()),'source digest')
        before=split_graph(row['original_graph'])
        after=split_graph(row['optimized_graph'])
        need(set(before)==set(after)==set(removals)|{'main'},'graph inventory')
        for name,count in removals.items():
            need(before[name][0]-after[name][0]==count and before[name][1]==after[name][1],
                 'removal or index-check count')
        want=[dict(level=level,route=route,returncode=0,stdout=out,stderr='')
              for level in ('-O0','-O3') for route in routes]
        need(row.get('results')==want,'native oracle inventory')
    return len(SEEDS),len(SEEDS)*len(CLASSES),sum(len(r['results']) for r in rows)
