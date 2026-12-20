"""Validate the matched stencil measurements and exact per-cell outputs."""
from pathlib import Path

from boundary_hyperfine_evidence import validate_cohort
from stencil_bench import CASES, MODES, SOURCES, source, expected, order


def validate(data, root=Path('.')):
    return validate_cohort(data,root,CASES,MODES,SOURCES,source,expected,order,
                           'repeated_stencil.py')


def validate_codegen(data, measurement, root=Path('.')):
    from boundary_bench import digest
    from stencil_codegen import SHAPES, NATIVE, SOURCES, shape

    def need(ok,message):
        if not ok:raise ValueError('stencil codegen: '+message)

    need(type(data.get('schema')) is int and data['schema']==1 and
         data.get('revision')==measurement.get('revision') and
         data.get('compiler_sha256')==measurement.get('compiler_sha256') and
         isinstance(data.get('utc'),str) and data['utc'].endswith('+00:00'),'provenance')
    need(data.get('sources')=={p:digest((root/p).read_bytes()) for p in SOURCES},'source inventory')
    cases=data.get('cases',[])
    need([(c.get('n'),c.get('repeats')) for c in cases]==
         [(n,r) for n,r in CASES if n in SHAPES],'case inventory')
    rows=[]
    for case in cases:
        n,repeats=case['n'],case['repeats']
        need(case.get('source_sha256')==digest(source(n,repeats).encode()),'generated source')
        modes=case.get('modes',{})
        need(list(modes)==list(NATIVE),'mode inventory')
        for mode,record in modes.items():
            asm=record.get('asm')
            need(isinstance(asm,str) and record.get('sha256')==digest(asm.encode()),'assembly hash')
            counts=shape(asm)
            need(record.get('shape')==counts,'instruction counts')
            rows.append(dict(n=n,mode=mode,**counts))
    return rows
