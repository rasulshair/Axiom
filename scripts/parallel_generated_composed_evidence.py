"""Validate complete generated all-pass native observations and exact checked traps."""
from datetime import datetime
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tests'))
from parallel_generated_composed import pass_line, MARKER
from parallel_float_composed import ROUTES, dispatch, file_hash, mode_names
from parallel_generated import cases, case, oracle_error, digest
from parallel_composed_evidence import hex_digest, validate_install


def require(condition, message):
    if not condition:
        raise ValueError('generated composed evidence: '+message)


def validate(record, detail=None, root=ROOT):
    root=Path(root)
    require(record.get('schema')==1, 'schema')
    require(record.get('generator_sha256')==file_hash(root/'tests/parallel_generated.py')
            and record.get('verifier_sha256')==file_hash(root/'tests/parallel_generated_composed.py'),
            'source fingerprint')
    validate_install(record,root,prefix='dec30',
                     provenance_name='ubuntu-20261230-generated-composed-provenance.json',
                     log_name='ubuntu-20261230-generated-composed-install.log')
    try:
        require(datetime.fromisoformat(record['utc']).utcoffset() is not None,'timestamp')
    except (KeyError,TypeError,ValueError) as error:
        raise ValueError('generated composed evidence: timestamp') from error
    inputs={(kind,n,ordinal):case(kind,n,ordinal)
            for ordinal,(kind,n) in enumerate(cases())}
    rows=record.get('records',[])
    expected=[(*identity,mode) for identity in inputs for mode in mode_names(True)]
    require([(r.get('kind'),r.get('n'),r.get('ordinal'),r.get('mode')) for r in rows]==expected,
            'observation inventory')
    dispatch_count=trap_count=0
    for row in rows:
        kind,n,ordinal=row['kind'],row['n'],row['ordinal']
        source,answer,eligible,trap=inputs[kind,n,ordinal]
        diagnostic=oracle_error(source,n,trap)
        require(row.get('case')==f'{kind}-{n}' and row.get('source_sha256')==digest(source),
                'source identity')
        require(row.get('flags')==ROUTES[row['mode']] and row.get('opt')=='-O3','route flags')
        require(type(row.get('status')) is int and row['status']==(2 if trap else 0)
                and row.get('stdout')==answer and row.get('stdout_sha256')==digest(answer)
                and row.get('stderr')==diagnostic and row.get('stderr_sha256')==digest(diagnostic),
                'native oracle')
        ir=row.get('llvm_ir')
        require(isinstance(ir,str) and 'define ' in ir and row.get('ir_sha256')==digest(ir)
                and hex_digest(row.get('executable_sha256')), 'IR or executable fingerprint')
        wanted=eligible and row['mode']=='parallel-all'
        require(row.get('dispatch') is wanted and dispatch(ir) is wanted,'callback dispatch')
        dispatch_count+=wanted
        trap_count+=trap
    if detail is not None:
        lines=set(detail.splitlines())
        for (kind,n,_),(source,answer,eligible,trap) in inputs.items():
            require(pass_line(f'{kind}-{n}',source,answer,oracle_error(source,n,trap),
                              eligible,trap) in lines,'missing release oracle')
        require(f'PASS {len(inputs)*len(mode_names())} {MARKER}' in lines,'missing release comparison count')
    return len(inputs),len(rows),dispatch_count,trap_count
