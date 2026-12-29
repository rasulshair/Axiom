"""Validate actual composed-schedule instrumented IR and setup lifecycle records."""
from datetime import datetime
from pathlib import Path
import re

from verify_parallel_schedule import (ROOT, NAMES, FLAGS, TSAN_FLAGS, LINK_FLAGS,
                                      SETTINGS, MODES, SOURCES, selected_cases, digest,
                                      mark, callback)


def require(condition, reason):
    if not condition:
        raise ValueError('parallel schedule race evidence: ' + reason)


def hex_hash(value, size=64):
    return isinstance(value, str) and re.fullmatch(f'[0-9a-f]{{{size}}}', value)


def validate(record, root=ROOT):
    require(record.get('schema') == 1 and record.get('flags') == FLAGS
            and record.get('tsan_flags') == TSAN_FLAGS and record.get('link_flags') == LINK_FLAGS
            and record.get('settings') == SETTINGS, 'protocol')
    require(hex_hash(record.get('compiler_base_revision'), 40)
            and hex_hash(record.get('compiler_base_tree'), 40)
            and hex_hash(record.get('compiler_sha256'))
            and '18.1.' in record.get('compiler_version', '')
            and '18.1.' in record.get('clang', ''), 'compiler provenance')
    require(datetime.fromisoformat(record['utc']).utcoffset() is not None, 'recording timestamp')
    require(record.get('source_hashes') ==
            {path: digest((Path(root)/path).read_bytes()) for path in SOURCES}, 'source fingerprint')
    inputs = selected_cases()
    rows = record.get('cases', [])
    require([row.get('name') for row in rows] == list(NAMES), 'case inventory')
    count = 0
    for row in rows:
        source, expected = inputs[row['name']]
        require(row.get('source_sha256') == digest(source)
                and hex_hash(row.get('binary_sha256')), 'case fingerprint')
        reference = row.get('reference', {})
        require(reference.get('flags') == ['-O3'] and type(reference.get('returncode')) is int
                and reference['returncode'] == 0 and reference.get('stdout') == expected
                and reference.get('stdout_sha256') == digest(expected) and reference.get('stderr') == ''
                and hex_hash(reference.get('binary_sha256')), 'direct baseline oracle')
        raw = row['raw_ir']
        require(row.get('raw_ir_sha256') == digest(raw)
                and row.get('marked_ir_sha256') == digest(mark(raw)), 'raw IR fingerprint')
        instrumented = row['instrumented_ir']
        require(row.get('instrumented_ir_sha256') == digest(instrumented), 'instrumented IR fingerprint')
        callback(instrumented)
        runs = row.get('runs', [])
        require([r.get('mode') for r in runs] == list(MODES), 'run inventory')
        for run in runs:
            require(type(run.get('returncode')) is int and run['returncode'] == 0
                    and run.get('stdout') == expected
                    and run.get('stdout_sha256') == digest(expected), 'native oracle')
            require(run.get('stderr') == MODES[run['mode']], 'worker lifecycle')
            count += 1
    return len(rows), count
