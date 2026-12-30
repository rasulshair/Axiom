"""Validate generated all-pass callback TSan instrumentation and worker lifecycle."""
from datetime import datetime
from pathlib import Path

from parallel_composed_evidence import validate_install, hex_digest
from verify_parallel_generated_race import (
    ROOT, FLAGS, TSAN_FLAGS, LINK_FLAGS, SETTINGS, MODES, FINGERPRINTS,
    eligible_cases, mark, callback, digest,
)


def require(condition, message):
    if not condition:
        raise ValueError('generated parallel race evidence: '+message)


def validate(record, root=ROOT):
    root = Path(root)
    require(record.get('schema') == 1 and record.get('flags') == FLAGS
            and record.get('tsan_flags') == TSAN_FLAGS and record.get('link_flags') == LINK_FLAGS
            and record.get('settings') == SETTINGS, 'protocol')
    validate_install(record, root, prefix='dec30',
                     provenance_name='ubuntu-20261230-generated-composed-provenance.json',
                     log_name='ubuntu-20261230-generated-composed-install.log')
    require('18.1.' in record.get('compiler_version', '')
            and '18.1.' in record.get('clang', ''), 'compiler provenance')
    require(datetime.fromisoformat(record['utc']).utcoffset() is not None, 'timestamp')
    require(record.get('source_hashes') ==
            {path: digest((root/path).read_bytes()) for path in FINGERPRINTS}, 'source fingerprint')
    inputs = eligible_cases()
    rows = record.get('cases', [])
    require([row.get('name') for row in rows] == list(inputs), 'case inventory')
    count = 0
    for row in rows:
        kind, n, ordinal, source, expected = inputs[row['name']]
        require((row.get('kind'), row.get('n'), row.get('ordinal')) == (kind, n, ordinal)
                and row.get('source_sha256') == digest(source)
                and hex_digest(row.get('binary_sha256')), 'case fingerprint')
        ref = row.get('reference', {})
        require(ref.get('flags') == ['-O3'] and type(ref.get('returncode')) is int
                and ref['returncode'] == 0 and ref.get('stdout') == expected
                and ref.get('stdout_sha256') == digest(expected) and ref.get('stderr') == ''
                and hex_digest(ref.get('binary_sha256')), 'reference oracle')
        raw = row['raw_ir']
        require(row.get('raw_ir_sha256') == digest(raw)
                and row.get('marked_ir_sha256') == digest(mark(raw)), 'raw IR fingerprint')
        inst = row['instrumented_ir']
        require(row.get('instrumented_ir_sha256') == digest(inst), 'instrumented IR fingerprint')
        callback(inst)
        runs = row.get('runs', [])
        require([run.get('mode') for run in runs] == list(MODES), 'run inventory')
        for run in runs:
            require(type(run.get('returncode')) is int and run['returncode'] == 0
                    and run.get('stdout') == expected
                    and run.get('stdout_sha256') == digest(expected), 'native oracle')
            require(run.get('stderr') == MODES[run['mode']], 'worker lifecycle')
            count += 1
    return len(rows), count
