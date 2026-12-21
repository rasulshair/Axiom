"""Validate exact source identities and flag-off/on array RSE evidence."""
import gzip
import json
from pathlib import Path

from boundary_bench import ACCEPTED, digest, parse_output
from ir_array_rse import cases
from saxpy_padding_study import static_counts
from saxpy_rse_study import SOURCES
from saxpy_store_evidence import body, need, sha
from saxpy_store_study import VARIANTS, STORES, expected, source


def validate_paths(data, root=Path('.')):
    need(type(data.get('schema')) is int and data['schema']==1 and data.get('accepted')==ACCEPTED,
         'array RSE provenance')
    need(sha(data.get('base_revision'),40),'array RSE base')
    for key in ('compiler_sha256','reference_sha256','runtime_sha256'):
        need(sha(data.get(key)),'array RSE binary hash')
    need(data.get('test_sha256')==digest((root/'tests/ir_array_rse.py').read_bytes()),
         'array RSE test source')
    want=[]
    routes=('accepted','[]',"['--via-ir']", "['--via-ir', '--ir-array-rse']",
            "['--via-ir', '--ir-cprop', '--ir-dse', '--ir-array-rse']")
    for name,text,removed,result in cases():
        for level in ('-O0','-O3'):
            for route in routes:
                want.append(dict(case=name,source_sha256=digest(text.encode()),
                                 level=level,route=route,result=list(result),removed=removed))
    need(data.get('rows')==want,'array RSE native case inventory or oracle')
    return len(list(cases())),len(want)


def validate_shape(data, previous, root=Path('.')):
    need(type(data.get('schema')) is int and data['schema']==1 and sha(data.get('base_revision'),40),
         'array RSE shape provenance')
    need(sha(data.get('compiler_sha256')) and sha(data.get('runtime_sha256')),
         'array RSE shape binary hash')
    need(data.get('prior_sha256')==digest(previous),'array RSE prior cohort hash')
    need(data.get('sources')=={p:digest((root/p).read_bytes()) for p in SOURCES},
         'array RSE shape source hashes')
    history=json.loads(gzip.decompress(previous))
    need(data['runtime_sha256']==history['runtime_sha256'],'array RSE runtime mismatch')
    historic={(r['variant'],r['a_store'],r['b_store']):r for r in history['rows']}
    inventory=[(v,a,b) for v in VARIANTS for a,b in STORES]
    rows=data.get('rows',[])
    need([(r.get('variant'),r.get('a_store'),r.get('b_store')) for r in rows]==inventory
         and all(type(r['a_store']) is bool and type(r['b_store']) is bool for r in rows),
         'array RSE shape inventory')
    out=[]
    for row,(v,a,b) in zip(rows,inventory):
        need(row.get('source_sha256')==digest(source(v,a,b).encode()),'array RSE program hash')
        modes=row.get('modes',[])
        need([r.get('enabled') for r in modes]==[False,True] and all(type(r['enabled']) is bool for r in modes),
             'array RSE switch inventory')
        old=next(r for r in historic[v,a,b]['modes'] if r['mode']=='slp')
        need(modes[0].get('binary_sha256')==old['binary_sha256'],'array RSE flag-off binary mismatch')
        graph_count=[]
        bounds=[]
        for m in modes:
            need(sha(m.get('binary_sha256')),'array RSE executable hash')
            graph=body(m,'graph')
            graph_count.append(graph.count('array_store '))
            bounds.append(graph.count('check_index '))
            ir,asm=body(m,'llvm'),body(m,'asm')
            body(m,'remarks',allow_empty=True)
            parse_output(body(m,'output').encode(),expected())
            counts=static_counts(ir,asm)
            need(m.get('counts')==counts,'array RSE static counts')
            out.append(dict(variant=v,a_store=a,b_store=b,enabled=m['enabled'],**counts))
        removed=int(b)+int(a and v=='constant')
        need(graph_count==[3+int(a)+int(b),3+int(a)+int(b)-removed] and bounds[0]==bounds[1],
             'array RSE proof or bounds count')
        need(modes[0]['counts']==old['counts'],'array RSE flag-off shape mismatch')
        for m in out[-2:]:
            m['removed']=removed if m['enabled'] else 0
    return out
