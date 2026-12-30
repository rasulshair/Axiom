"""Validate multi-dispatch native oracle, actual IR and install provenance."""
from datetime import datetime
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from parallel_multi_dispatch import CASES,MARKER,program,inspect_ir,pass_line,digest
from parallel_float_composed import ROUTES,mode_names,file_hash
from parallel_composed_evidence import validate_install,hex_digest


def require(condition,message):
    if not condition:
        raise ValueError('multi-dispatch evidence: '+message)


def validate(record,detail=None,root=ROOT):
    root=Path(root)
    require(record.get('schema')==1 and
            record.get('generator_sha256')==file_hash(root/'tests/parallel_multi_dispatch.py'),'source fingerprint')
    validate_install(record,root,prefix='dec30-multi',
                     provenance_name='ubuntu-20261230-multi-dispatch-provenance.json',
                     log_name='ubuntu-20261230-multi-dispatch-install.log')
    require(datetime.fromisoformat(record['utc']).utcoffset() is not None,'timestamp')
    rows=record.get('records',[])
    require([(r.get('kind'),r.get('n'),r.get('mode')) for r in rows]==
            [(kind,n,mode) for kind,n in CASES for mode in mode_names(True)],'observation inventory')
    dispatches=traps=0
    for row in rows:
        kind,n,mode=row['kind'],row['n'],row['mode']
        source,answer,diagnostic=program(kind,n)
        require(row.get('case')==f'{kind}-{n}' and row.get('source_sha256')==digest(source),'source fingerprint')
        require(row.get('flags')==ROUTES[mode] and row.get('opt')=='-O3','route flags')
        require(type(row.get('status')) is int and row['status']==(2 if diagnostic else 0)
                and row.get('stdout')==answer and row.get('stdout_sha256')==digest(answer)
                and row.get('stderr')==diagnostic and row.get('stderr_sha256')==digest(diagnostic),'native oracle')
        ir=row.get('llvm_ir')
        require(isinstance(ir,str) and 'define ' in ir and row.get('ir_sha256')==digest(ir)
                and hex_digest(row.get('executable_sha256')),'IR or executable fingerprint')
        actual=inspect_ir(ir,mode=='parallel-all',bool(diagnostic))
        require(row.get('lifecycle')==actual,'lifecycle')
        dispatches+=actual['run']
        traps+=bool(diagnostic)
    if detail is not None:
        lines=set(detail.splitlines())
        for kind,n in CASES:
            require(pass_line(kind,n,*program(kind,n)) in lines,'missing release oracle')
        require(f'PASS {len(CASES)*len(mode_names())} {MARKER}' in lines,'missing release comparison count')
    return len(CASES),len(rows),dispatches,traps
