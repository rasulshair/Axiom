"""Check one complete set of exact native differential observations."""
import hashlib
from pathlib import Path
import re
from parallel_generated import MODES, case, cases, digest, oracle_error

ROOT=Path(__file__).resolve().parents[1]

def require(condition,error):
    if not condition:raise ValueError(error)

def validate_parallel_generated(rows):
    require(rows and rows[0].get('kind')=='header','missing generated parallel header')
    h=rows[0]
    inventory=list(cases())
    require(h['schema']==1 and h['utc'] and
            re.fullmatch(r'[0-9a-f]{40}',h['revision']) and
            re.fullmatch(r'[0-9a-f]{64}',h['compiler_sha256']) and
            h['generator_sha256']==hashlib.sha256((ROOT/'tests/parallel_generated.py').read_bytes()).hexdigest() and
            h['modes']=={k:list(v) for k,v in MODES.items()},
            'wrong generated parallel provenance')
    require(h['cases']==len(inventory) and len(rows)==len(inventory)+1,
            'incomplete generated parallel observations')
    distinct=set()
    eligible_count=trap_count=0
    for i,((kind,n),row) in enumerate(zip(inventory,rows[1:])):
        src,output,eligible,trap=case(kind,n,i)
        diagnostic=oracle_error(src,n,trap)
        require((row['kind'],row['n'],row['ordinal'])==(kind,n,i) and
                row['source_sha256']==digest(src) and row['expected_sha256']==digest(output) and
                row['source_sha256'] not in distinct and
                re.fullmatch(r'[0-9a-f]{64}',row['ir_sha256']),
                'wrong generated parallel program identity')
        distinct.add(row['source_sha256'])
        require(row['eligible'] is eligible and row['outlined'] is eligible and row['trap'] is trap and
                row['diagnostic']==diagnostic,'wrong generated parallel legality or diagnostic')
        require([m['mode'] for m in row['modes']]==list(MODES),'wrong generated parallel mode inventory')
        for m in row['modes']:
            require(type(m['returncode']) is int and m['returncode']==(2 if trap else 0) and
                    m['stdout_sha256']==digest(output) and m['stderr_sha256']==digest(diagnostic),
                    'wrong generated parallel native outcome')
        eligible_count+=eligible;trap_count+=trap
    return len(distinct),len(MODES),eligible_count,trap_count
