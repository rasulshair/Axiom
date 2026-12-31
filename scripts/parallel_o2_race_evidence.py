"""Check actual O2 instrumentation, normal worker lifecycle and injected fallback."""
from pathlib import Path

from parallel_o2_composed_evidence import require, validate_provenance, hex_digest
from verify_parallel_o2_race import (ROOT, FLAGS, TSAN_FLAGS, LINK_FLAGS, MULTI_LINK_FLAGS,
                                     SETTINGS, MODES, SOURCES, eligible_cases, mark, callback,
                                     marker, digest)


def validate(record, root=ROOT):
    validate_provenance(record, Path(root), SOURCES)
    require(record.get('flags') == FLAGS and record.get('tsan_flags') == TSAN_FLAGS
            and record.get('link_flags') == LINK_FLAGS
            and record.get('multi_link_flags') == MULTI_LINK_FLAGS
            and record.get('settings') == SETTINGS and '18.1.' in record.get('clang',''),
            'race protocol')
    inputs = eligible_cases()
    rows = record['cases']
    require([row['name'] for row in rows] == list(inputs),'race case inventory')
    count = 0
    for row in rows:
        source,expected,multi,n = inputs[row['name']]
        require(row['multi'] is multi and row['n'] == n and row['source_sha256'] == digest(source)
                and hex_digest(row['binary_sha256']), 'race identity')
        ref = row['reference']
        require(ref['flags'] == ['-O2'] and type(ref['returncode']) is int
                and ref['returncode'] == 0 and ref['stdout'] == expected
                and ref['stdout_sha256'] == digest(expected) and ref['stderr'] == ''
                and hex_digest(ref['binary_sha256']), 'race reference oracle')
        raw,inst = row['raw_ir'],row['instrumented_ir']
        require(row['raw_ir_sha256'] == digest(raw)
                and row['marked_ir_sha256'] == digest(mark(raw,multi))
                and row['instrumented_ir_sha256'] == digest(inst), 'race IR fingerprint')
        callback(inst,multi)
        require([obs['mode'] for obs in row['runs']] == list(MODES), 'race mode inventory')
        for obs in row['runs']:
            require(type(obs['returncode']) is int and obs['returncode'] == 0
                    and obs['stdout'] == expected and obs['stdout_sha256'] == digest(expected),
                    'race native oracle')
            require(obs['stderr'] == marker(n,multi,obs['mode']), 'race worker lifecycle')
            count += 1
    return len(rows),count
