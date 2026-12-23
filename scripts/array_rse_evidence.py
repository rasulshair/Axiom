"""Validate exact source identities and flag-off/on array RSE evidence."""
import gzip
import json
import re
from pathlib import Path

from boundary_bench import ACCEPTED, digest, parse_output
from ir_array_rse import cases, stencil_cases
from stencil_rse_shape import float_store_sites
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
    graphs = data.get('stencil_graphs')
    expected = list(stencil_cases())
    need(isinstance(graphs,list) and len(graphs)==len(expected),'stencil graph inventory')
    for record,(name,text,removed,_) in zip(graphs,expected):
        need(isinstance(record,dict) and record.get('case')==name and
             record.get('source_sha256')==digest(text.encode()) and
             type(record.get('removed')) is int and record['removed']==removed,'stencil graph source identity')
        before,after=record.get('before'),record.get('after')
        need(isinstance(before,str) and isinstance(after,str) and
             before.startswith('fn sweep -> void\n') and after.startswith('fn sweep -> void\n'),
             'stencil graph text')
        def locations(graph, operation):
            return re.findall(r'\b'+operation+r' .*?(@[0-9]+:[0-9]+)$',graph,re.M)
        indices=locations(before,'check_index dim=0')
        need(len(indices)==13 and before.count('check_index ')==after.count('check_index ')==13 and
             indices==locations(after,'check_index dim=0'),'stencil index locations')
        stores=locations(before,'array_store')
        need(len(stores)==7 and locations(after,'array_store')==
             (stores[:-2]+stores[-1:] if removed else stores),'stencil exact boundary store')
        calls=locations(before,'call_void sweep')
        need(len(calls)==2 and calls==locations(after,'call_void sweep'),'stencil sweep calls')
        if not removed:
            need(before==after,'stencil refusal changed graph')
    return len(list(cases())),len(want)


def validate_stencil_llvm(data, paths, root=Path('.')):
    need(isinstance(data,dict) and type(data.get('schema')) is int and data['schema']==1 and
         sha(data.get('base_revision'),40) and data['base_revision']==paths['base_revision'] and
         data.get('compiler_sha256')==paths['compiler_sha256'] and
         data.get('test_sha256')==digest((root/'tests/ir_array_rse.py').read_bytes()),
         'stencil LLVM provenance')
    expected=[(name,digest(text.encode()),level,removed)
              for name,text,removed,_ in stencil_cases() for level in ('-O0','-O3')]
    rows=data.get('rows')
    need(isinstance(rows,list) and all(isinstance(row,dict) for row in rows) and
         [(row.get('case'),row.get('source_sha256'),row.get('level'),row.get('graph_removed'))
          for row in rows]==expected,'stencil LLVM inventory')
    for row in rows:
        modes=row.get('modes')
        need(isinstance(modes,list) and len(modes)==2 and
             all(isinstance(m,dict) for m in modes) and
             [m.get('enabled') for m in modes]==[False,True] and
             all(type(m['enabled']) is bool for m in modes),'stencil LLVM modes')
        for mode in modes:
            ir=mode.get('llvm')
            need(isinstance(ir,str) and ir.startswith('; ModuleID') and
                 mode.get('llvm_sha256')==digest(ir.encode()),'stencil LLVM artifact')
            need(type(mode.get('float_store_sites')) is int and
                 mode['float_store_sites']==float_store_sites(ir),'stencil LLVM store count')
        same=modes[0]['llvm']==modes[1]['llvm']
        need(type(row.get('identical_llvm')) is bool and row['identical_llvm']==same,
             'stencil LLVM identity')
        if row['graph_removed']==0:
            need(same,'stencil refusal LLVM identity')
        if row['level']=='-O0':
            need(modes[0]['float_store_sites']-modes[1]['float_store_sites']==row['graph_removed'],
                 'stencil O0 store disposition')
    return rows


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
