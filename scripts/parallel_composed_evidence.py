"""Validate exact combined-pass native outputs and separately installed reference."""
from datetime import datetime
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tests'))
from parallel_float_composed import ROUTES, NATIVE_MODE_MARKER, dispatch, file_hash, mode_names, pass_line
from parallel_float_edges import cases, digest


def require(condition, message):
    if not condition:
        raise ValueError('parallel composed evidence: ' + message)


def hex_digest(value, size=64):
    return isinstance(value, str) and re.fullmatch(f'[a-f0-9]{{{size}}}', value)


def validate_install(record, root=ROOT, *, prefix='dec29',
                     provenance_name='ubuntu-20261229-composed-provenance.json',
                     log_name='ubuntu-20261229-composed-install.log'):
    root = Path(root)
    evidence = root/'metrics/verification'
    provenance = json.loads((evidence/provenance_name).read_text())
    log = (evidence/log_name).read_text()
    require(provenance.get('schema') == 1 and provenance.get('install_log_sha256') == digest(log)
            and provenance.get('reference_runtime_enabled') is False
            and provenance.get('compiler_runtime_enabled') is True, 'installation provenance')
    for role, path in (('reference', f'{prefix}-reference-install/bin/axc'),
                       ('compiler', f'{prefix}-parallel-install/bin/axc')):
        require(hex_digest(record.get(role+'_revision'), 40)
                and record[role+'_revision'] == provenance.get(role+'_revision')
                and hex_digest(provenance.get(role+'_tree'), 40)
                and hex_digest(record.get(role+'_sha256'))
                and record[role+'_sha256'] == provenance.get(role+'_sha256')
                and f"{record[role+'_sha256']}  {path}" in log.splitlines(),
                'compiler/reference provenance')
    require(hex_digest(record.get('runtime_sha256'))
            and record['runtime_sha256'] == provenance.get('runtime_sha256')
            and f"{record['runtime_sha256']}  {prefix}-parallel-install/bin/libaxiom_parallel_rt.a" in log.splitlines(),
            'runtime provenance')
    return provenance


def validate(record, detail=None, root=ROOT):
    root = Path(root)
    require(record.get('schema') == 1, 'schema')
    require(record.get('generator_sha256') == file_hash(root/'tests/parallel_float_edges.py')
            and record.get('verifier_sha256') == file_hash(root/'tests/parallel_float_composed.py'),
            'source fingerprint')
    validate_install(record, root)
    try:
        require(datetime.fromisoformat(record['utc']).utcoffset() is not None, 'timestamp')
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError('parallel composed evidence: timestamp') from error
    inputs = {name: (source, answer, eligible) for name, source, answer, eligible in cases()}
    expected = [(name, mode) for name in inputs for mode in mode_names(True)]
    rows = record.get('records', [])
    require([(r.get('case'), r.get('mode')) for r in rows] == expected, 'observation inventory')
    callback_count = 0
    for row in rows:
        source, answer, eligible = inputs[row['case']]
        require(row.get('source_sha256') == digest(source), 'source fingerprint')
        require(row.get('flags') == ROUTES[row['mode']] and row.get('opt') == '-O3', 'route flags')
        require(type(row.get('status')) is int and row['status'] == 0
                and row.get('stderr') == '' and row.get('stdout') == answer
                and row.get('stdout_sha256') == digest(answer), 'native oracle')
        ir = row.get('llvm_ir')
        require(isinstance(ir, str) and 'define ' in ir and row.get('ir_sha256') == digest(ir)
                and hex_digest(row.get('executable_sha256')), 'IR or executable fingerprint')
        wanted = eligible and row['mode'] == 'parallel-all'
        require(row.get('dispatch') is wanted and dispatch(ir) is wanted, 'callback dispatch')
        callback_count += wanted
    if detail is not None:
        for name, (source, answer, eligible) in inputs.items():
            require(pass_line(name, source, answer, eligible) in detail.splitlines(), 'missing release oracle')
        require(f'PASS {len(inputs)*len(mode_names())} {NATIVE_MODE_MARKER}' in detail.splitlines(),
                'missing release comparison count')
    return len(inputs), len(rows), callback_count
