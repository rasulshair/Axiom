"""Check the same-value store controls and raw compiler artifact provenance."""
from pathlib import Path
import re

from boundary_bench import ACCEPTED, digest, parse_output
from saxpy_padding_study import static_counts
from saxpy_store_study import MODES, SOURCES, STORES, VARIANTS, expected, source, mode_flags


def need(condition, detail):
    if not condition:
        raise ValueError('SAXPY redundant store: '+detail)


def sha(value, width=64):
    return isinstance(value,str) and re.fullmatch(r'[0-9a-f]{%d}' % width,value) is not None


def body(row, key, allow_empty=False):
    artifact=row.get(key,{})
    text=artifact.get('text')
    need(isinstance(text,str) and (allow_empty or text) and artifact.get('sha256')==digest(text.encode()),
         'artifact '+key)
    return text


def validate(data, root=Path('.')):
    need(type(data.get('schema')) is int and data['schema']==1 and data.get('accepted')==ACCEPTED,
         'provenance')
    for key in ('revision','compiler_revision'):
        need(sha(data.get(key),40),'revision')
    for key in ('compiler_sha256','reference_sha256','runtime_sha256'):
        need(sha(data.get(key)),'compiler/runtime hash')
    need(data.get('sources')=={p:digest((root/p).read_bytes()) for p in SOURCES},'source hashes')
    inventory=[(v,a,b) for v in VARIANTS for a,b in STORES]
    rows=data.get('rows',[])
    need([(r.get('variant'),r.get('a_store'),r.get('b_store')) for r in rows]==inventory
         and all(type(r['a_store']) is bool and type(r['b_store']) is bool for r in rows),'case inventory')
    out=[]
    for row,(v,a,b) in zip(rows,inventory):
        need(row.get('source_sha256')==digest(source(v,a,b).encode()),'program hash')
        need(sha(row.get('reference_sha256')),'accepted executable hash')
        parse_output(body(row,'reference_output').encode(),expected())
        graph,scalar,llvm=(body(row,k) for k in ('graph','scalar_passes','llvm_o0'))
        want=3+int(a)+int(b)
        need(graph.count('array_store ')==scalar.count('array_store ')==want,
             'array store count before/after scalar passes')
        gep=len(re.findall(r'getelementptr inbounds double, ptr [^,\n]+, i64 31',llvm))
        need(gep==int(a)+int(b),'explicit O0 element addresses')
        modes=row.get('modes',[])
        need([r.get('mode') for r in modes]==list(MODES),'mode inventory')
        for m,mode in zip(modes,MODES):
            need(sha(m.get('binary_sha256')) and m.get('flags')==mode_flags(v,mode),'mode flags or binary')
            ir,asm=body(m,'llvm'),body(m,'asm')
            body(m,'remarks',allow_empty=True)
            parse_output(body(m,'output').encode(),expected())
            counts=static_counts(ir,asm)
            need(m.get('counts')==counts,'static counts')
            out.append(dict(variant=v,a_store=a,b_store=b,mode=mode,array_stores=want,
                            explicit_o0_gep=gep,**counts))
    return out
