"""Validate the complete raw worker-callback binary64 comparison archive."""
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re

from parallel_float_edges import cases, digest, expect_dispatch, routes

ROOT = Path(__file__).resolve().parents[1]
HEX64 = re.compile(r'[0-9a-f]{64}')


def require(condition, message):
    if not condition:
        raise ValueError('parallel float evidence: ' + message)


def validate(record, detail=None, root=ROOT):
    require(record.get('schema') == 2, 'schema')
    require(all(isinstance(record.get(k), str) and HEX64.fullmatch(record[k])
                for k in ('compiler_sha256', 'reference_sha256', 'generator_sha256')),
            'invalid compiler or generator fingerprint')
    require(record['generator_sha256'] ==
            hashlib.sha256((root / 'tests/parallel_float_edges.py').read_bytes()).hexdigest(),
            'generator changed')
    require(isinstance(record.get('reference_revision'), str) and
            re.fullmatch(r'[0-9a-f]{40}', record['reference_revision']), 'reference revision')
    evidence = root / 'metrics/verification'
    baseline = json.loads((evidence / 'ubuntu-20261228-provenance.json').read_text())
    install = (evidence / 'ubuntu-20261228-install-reproduction.log').read_text()
    require(record['reference_revision'] == baseline['main_commit'] and
            f"{record['reference_sha256']}  ./bin/axc" in install.splitlines(),
            'reference does not match verified main installation')
    try:
        utc = datetime.fromisoformat(record['utc'])
        require(utc.utcoffset() is not None, 'missing time zone')
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError('parallel float evidence: invalid recording time') from error
    expected = {(name, mode, opt): (source, answer, eligible, flags)
                for name, source, answer, eligible in cases()
                for mode, opt, flags in routes(name, reference=True)}
    rows = record.get('records')
    require(isinstance(rows, list) and len(rows) == len(expected), 'incomplete observations')
    seen = set()
    callback_count = 0
    for row in rows:
        key = (row.get('case'), row.get('mode'), row.get('opt'))
        require(key in expected and key not in seen, 'missing or repeated mode')
        seen.add(key)
        source, answer, eligible, flags = expected[key]
        require(row.get("flags") == flags, "incorrect route flags")
        require(row.get('source_sha256') == digest(source) and
                row.get('assertions') == source.count('print('), 'source or assertion mismatch')
        require(type(row.get('status')) is int and row['status'] == 0 and row.get('stderr') == '' and
                row.get('stdout') == answer and row.get('stdout_sha256') == digest(answer),
                'native oracle mismatch')
        ir = row.get('llvm_ir')
        require(isinstance(ir, str) and 'define' in ir and row.get('ir_sha256') == digest(ir),
                'missing or changed LLVM IR')
        expected_dispatch = expect_dispatch(eligible, key[1])
        calls = [line for line in ir.splitlines() if 'call ' in line and '@ax_team_run(' in line]
        require(row.get('dispatch') is expected_dispatch and
                ('@ax.parallel.k.' in ir) == expected_dispatch and
                bool(calls) == expected_dispatch and
                all('@ax.parallel.k.' in line for line in calls), 'callback shape mismatch')
        callback_count += expected_dispatch
    require(seen == set(expected), 'incomplete mode inventory')
    if detail is not None:
        for name, source, answer, eligible in cases():
            line = (f'PASS {name}: {digest(source)} {digest(answer)} '
                    f'{source.count("print(")} assertions; candidate={eligible}')
            require(line in detail, 'missing release oracle')
        local_count = sum(key[1] != "reference-direct" for key in expected)
        require(f'PASS {local_count} binary64 native comparisons; '
                'callback presence/refusal matched' in detail, 'missing release comparison count')
    return len(list(cases())), len(rows), callback_count
