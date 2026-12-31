"""Check complete O2 native composition evidence, including refusals and exact trap output."""
from datetime import datetime
import gzip
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'tests'))
from parallel_o2_composed import ROUTES, SOURCES, cases, check_ir, digest, file_hash, pass_line
from parallel_composed_evidence import hex_digest

PROVENANCE = 'ubuntu-20261231-parallel-o2-provenance.json'
BUILD_LOG = 'ubuntu-20261231-rse-o2-builds.log.gz'
SERIAL_PROVENANCE = 'ubuntu-20261231-rse-o2-provenance.json'
INSTALL_LOG = 'ubuntu-20261231-parallel-install.log.gz'


def require(condition, message):
    if not condition:
        raise ValueError('parallel O2 evidence: '+message)


def validate_provenance(record, root, sources):
    evidence = Path(root)/'metrics/verification'
    p = json.loads((evidence/PROVENANCE).read_text())
    serial = json.loads((evidence/SERIAL_PROVENANCE).read_text())
    build_log = gzip.decompress((evidence/BUILD_LOG).read_bytes()).decode()
    install_log = gzip.decompress((evidence/INSTALL_LOG).read_bytes()).decode()
    require(record.get('schema') == 1 and p == record.get('provenance') and p.get('schema') == 1
            and p['serial_provenance_sha256'] == file_hash(evidence/SERIAL_PROVENANCE)
            and p['install_log_sha256'] == digest(install_log)
            and serial['build_log_sha256'] == digest(build_log)
            and serial['candidate_tree'] == serial['build_candidate_tree'], 'installation provenance')
    for role, source_role, lines, prefix in (
        ('reference', 'reference', build_log.splitlines(), '/work/evidence/dec31-reference-v1-install/bin/'),
        ('compiler', 'candidate', install_log.splitlines(), '/work/evidence/dec31-parallel-install/bin/')):
        for label in ('revision', 'tree'):
            require(hex_digest(p[role+'_'+label], 40)
                    and p[role+'_'+label] == serial[source_role+'_'+label], 'tree provenance')
        value = record.get(role+'_sha256')
        require(hex_digest(value) and value == p[role+'_sha256']
                and f'{value}  {prefix}axc' in lines, 'installed compiler identity')
    value = record.get('runtime_sha256')
    require(hex_digest(value) and value == p['runtime_sha256']
            and f'{value}  /work/evidence/dec31-parallel-install/bin/libaxiom_parallel_rt.a' in install_log.splitlines(),
            'parallel runtime identity')
    require(record['compiler_sha256'] != record['reference_sha256']
            and '18.1.' in record['compiler_version'] and '18.1.' in record['reference_version']
            and datetime.fromisoformat(record['utc']).utcoffset() is not None
            and record.get('source_hashes') == {path:file_hash(Path(root)/path) for path in sources},
            'compiler/source provenance')


def validate(record, root=ROOT, detail=None):
    validate_provenance(record, root, SOURCES)
    inputs = {name:(src, expected, error, eligible, multi) for name,src,expected,error,eligible,multi,_ in cases()}
    rows = record['rows']
    require([(r['name'],r['mode']) for r in rows] == [(name,mode) for name in inputs for mode in ROUTES],
            'observation inventory')
    traps = dispatches = 0
    for row in rows:
        source, expected, error, eligible, multi = inputs[row['name']]
        require(row['source_sha256'] == digest(source) and row['flags'] == ROUTES[row['mode']]
                and hex_digest(row['binary_sha256']), 'case/route fingerprint')
        require(type(row['result'][0]) is int and row['result'] == [2 if error else 0, expected, error],
                'native oracle')
        ir = row['raw_ir']
        require(row['ir_sha256'] == digest(ir), 'IR fingerprint')
        check_ir(ir, row['mode'], eligible, multi, error)
        traps += bool(error)
        dispatches += row['mode'] == 'parallel-all' and eligible
    if detail is not None:
        require([line for line in detail.splitlines() if line.endswith(' O2 native oracle and callback contract')]
                == [pass_line(name) for name in inputs], 'live O2 result inventory')
    return len(inputs), len(rows), traps, dispatches
