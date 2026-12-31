"""Validate historical native-equivalence observations for pass-selected inspection."""
from datetime import datetime
import gzip
import json
from pathlib import Path
import re
from verify_parallel_inspection import ROOT, LEVELS, PASSES, SOURCE_FILES, cases, digest, file_hash


def require(condition, message):
    if not condition:
        raise ValueError('parallel inspection evidence: ' + message)


def is_sha(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def validate(record, root=ROOT, check_current_source=False):
    root = Path(root)
    roles = ('reference', 'previous', 'candidate')
    require(record['schema'] == 1 and datetime.fromisoformat(record['utc']).utcoffset() is not None,
            'schema/time')
    hashes = record['compiler_sha256']
    versions = record['compiler_versions']
    require(set(hashes) == set(versions) == set(roles)
            and all(is_sha(v) for v in hashes.values()) and len(set(hashes.values())) == 3
            and all(v.startswith('axc ') and 'LLVM ' in v for v in versions.values()), 'compiler provenance')
    require(record['generator_sha256'] == file_hash(root/'scripts/verify_parallel_inspection.py')
            and record['fixture_sha256'] == file_hash(root/'examples/inspection/parallel_bound.ax'),
            'fixture/recorder provenance')
    sources = record['source_sha256']
    require(set(sources) == set(SOURCE_FILES) and all(is_sha(v) for v in sources.values()),
            'source provenance')
    evidence = root/'metrics/verification'
    old_path = evidence/'ubuntu-20261231-parallel-o2-provenance.json'
    old = json.loads(old_path.read_text())
    build = json.loads((evidence/'ubuntu-20261231-parallel-inspection-provenance.json').read_text())
    require(build['schema'] == 1 and build['prior_provenance_sha256'] == file_hash(old_path)
            and hashes['reference'] == old['reference_sha256']
            and hashes['previous'] == old['compiler_sha256']
            and hashes['candidate'] == build['candidate_sha256']
            and sources == build['candidate_source_sha256']
            and build['build_log_sha256'] == digest(gzip.decompress(
                (evidence/'ubuntu-20261231-parallel-inspection-build.log.gz').read_bytes()).decode())
            and set(build['build_options']) == {'AX_PARALLEL_RUNTIME:BOOL=ON', 'BUILD_TESTING:BOOL=OFF',
                                               'CMAKE_BUILD_TYPE:STRING=Release',
                                               'CMAKE_CXX_COMPILER:FILEPATH=/usr/bin/clang++-18'},
            'independent build provenance')
    if check_current_source:
        require(all(file_hash(root/p) == h for p, h in sources.items()), 'current source mismatch')
    inputs = {name: (source, answer, error) for name, source, answer, error in cases(root)}
    references = record['references']
    require([(r['case'], r['level']) for r in references]
            == [(name, level) for name in inputs for level in LEVELS], 'reference inventory')
    for r in references:
        _, answer, error = inputs[r['case']]
        require(type(r['result'][0]) is int and r['result'] == [2 if error else 0, answer, error]
                and is_sha(r['binary_sha256']), 'reference oracle')
    rows = record['pairs']
    require([(r['case'], r['level'], r['flags']) for r in rows]
            == [(name, level, [level, '--via-ir', '--parallel-workers=4', *passes])
                for name in inputs for level in LEVELS for passes in PASSES], 'paired inventory')
    for row in rows:
        source, answer, error = inputs[row['case']]
        require(row['source_sha256'] == digest(source), 'source identity')
        sides = row['observations']
        require([s['role'] for s in sides] == ['previous', 'candidate'], 'paired roles')
        for s in sides:
            require(type(s['result'][0]) is int and s['result'] == [2 if error else 0, answer, error]
                    and is_sha(s['binary_sha256']), 'native oracle')
            require(s['ir_sha256'] == digest(s['ir']) and s['assembly_sha256'] == digest(s['assembly'])
                    and 'define' in s['ir'] and s['assembly'], 'IR/assembly digest')
        require(all(sides[0][k] == sides[1][k] for k in ('ir', 'assembly', 'binary_sha256')),
                'native output changed')
    return len(references), len(rows), sum(bool(inputs[r['case']][2]) for r in rows)*2
