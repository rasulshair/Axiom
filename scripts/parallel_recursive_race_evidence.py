"""Validate recursive worker dispatch order, result, and actual instrumentation."""
from pathlib import Path
from parallel_o2_composed_evidence import validate_provenance, hex_digest, require
from verify_parallel_recursive_race import (ROOT, SOURCES, eligible_cases, program, flags, mark,
                                            instrumented_callbacks, marker, digest,
                                            TSAN_FLAGS, LINK_FLAGS, SETTINGS, MODES)


def validate(record, root=ROOT):
    validate_provenance(record,Path(root),SOURCES)
    require(record['tsan_flags']==TSAN_FLAGS and record['link_flags']==LINK_FLAGS
            and record['settings']==SETTINGS and '18.1.' in record['clang'], 'recursive race protocol')
    rows=record['rows']
    require([(row['kind'],row['n'],row['depth'],row['opt']) for row in rows]==eligible_cases(),
            'recursive race case inventory')
    runs=0
    for row in rows:
        kind,n,depth,opt=(row[key] for key in ('kind','n','depth','opt'))
        source,answer,error=program(kind,n,depth)
        require(not error and row['source_sha256']==digest(source)
                and row['flags']==flags(opt,'parallel-all') and hex_digest(row['binary_sha256']),
                'recursive race fingerprint')
        ref=row['reference']
        require(ref['flags']==[opt] and type(ref['returncode']) is int and ref['returncode']==0
                and ref['stdout']==answer and ref['stderr']=='' and hex_digest(ref['binary_sha256']),
                'recursive race reference oracle')
        raw,inst=row['raw_ir'],row['instrumented_ir']
        require(row['raw_ir_sha256']==digest(raw) and row['marked_ir_sha256']==digest(mark(raw,kind))
                and row['instrumented_ir_sha256']==digest(inst),'recursive race IR fingerprint')
        instrumented_callbacks(inst,kind)
        require([obs['mode'] for obs in row['runs']]==list(MODES),'recursive race mode inventory')
        for obs in row['runs']:
            require(type(obs['returncode']) is int and obs['returncode']==0 and obs['stdout']==answer,
                    'recursive race native oracle')
            require(obs['stderr']==marker(kind,n,depth,obs['mode']), 'recursive race order/lifecycle')
            runs+=1
    return len(rows),runs
