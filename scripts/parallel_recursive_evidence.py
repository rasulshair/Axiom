"""Validate the independent recursive source and runtime observations."""
from pathlib import Path
from parallel_o2_composed_evidence import validate_provenance, hex_digest, require
from parallel_recursive import (ROOT, CASES, LEVELS, ROUTES, SOURCES, program, digest, flags,
                                inspect_ir, pass_line, callback_names)


def validate(record, root=ROOT, detail=None):
    validate_provenance(record,Path(root),SOURCES)
    inputs={f'{kind}-{n}-{depth}':(kind,n,depth,*program(kind,n,depth)) for kind,n,depth in CASES}
    rows=record['rows']
    require([(row['name'],row['opt'],row['mode']) for row in rows]
            ==[(name,opt,mode) for name in inputs for opt in LEVELS for mode in ROUTES],
            'recursive observation inventory')
    traps=dispatches=0
    for row in rows:
        kind,n,depth,source,answer,error=inputs[row['name']]
        require((row['kind'],row['n'],row['depth'])==(kind,n,depth)
                and row['source_sha256']==digest(source)
                and row['flags']==flags(row['opt'],row['mode'])
                and hex_digest(row['binary_sha256']), 'recursive source/route identity')
        require(type(row['result'][0]) is int
                and row['result']==[2 if error else 0,answer,error], 'recursive native oracle')
        ir=row['raw_ir']
        require(row['ir_sha256']==digest(ir),'recursive LLVM fingerprint')
        inspect_ir(ir,kind,row['mode'])
        traps+=bool(error)
        dispatches+=bool(callback_names(kind,row['mode']))
    if detail is not None:
        require([line for line in detail.splitlines() if line.startswith('PASS recursive ')]
                ==[pass_line(kind,n,depth,src,answer,error)
                   for kind,n,depth,src,answer,error in inputs.values()], 'live recursion inventory')
    return len(inputs),len(rows),traps,dispatches
