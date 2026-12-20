"""Check bounded-runtime test records separately from compiler coverage."""
import hashlib
import json
import math
from pathlib import Path

from graph_runtime_evidence import require
from verify_parallel import BASE, ENV, MODES, SOURCES, WRAPS

PASS = b'PASS worker bounds, exact partition, repeated dispatch, overflow-sized ranges, independent teams, rejected reentry/overlap, partial setup rollback, allocation/condition fallback and teardown\n'


def validate_parallel(record, folder):
    require(record['schema'] == 1 and record['utc'] and record['wrappers'] == WRAPS
            and record['source_hashes'] == {p:hashlib.sha256(Path(p).read_bytes()).hexdigest()
                                            for p in [*SOURCES,'scripts/verify_parallel.py']},
            'wrong bounded-runtime source provenance')
    require(set(record['modes']) == set(MODES), 'missing bounded-runtime verification mode')
    for mode, (compiler, flags) in MODES.items():
        r = record['modes'][mode]
        log = (folder/f'parallel-{mode}.log').read_bytes()
        build = (folder/f'parallel-{mode}-build.log').read_bytes()
        require(type(r['returncode']) is int and r['returncode'] == 0 and r['flags'] == BASE+flags
                and r['settings'] == ENV.get(mode,{}) and ('18.1.8' in r['compiler'] if compiler == 'clang-18' else '13.' in r['compiler']),
                'wrong or failed bounded-runtime configuration')
        require(log == PASS and not build and r['log_sha256'] == hashlib.sha256(log).hexdigest()
                and r['build_log_sha256'] == hashlib.sha256(build).hexdigest(), 'wrong bounded-runtime raw outcome')
    raw = (folder/'parallel-coverage.json').read_bytes()
    text = (folder/'parallel-coverage.txt').read_bytes()
    require(record['coverage_sha256'] == hashlib.sha256(raw).hexdigest()
            and record['coverage_text_sha256'] == hashlib.sha256(text).hexdigest(), 'changed bounded-runtime coverage evidence')
    data = json.loads(raw)['data'][0]
    require(len(data['files']) == 1 and data['files'][0]['filename'] == 'runtime/axiom_parallel.c'
            and data['files'][0]['summary'] == data['totals'], 'wrong bounded-runtime coverage scope')
    for kind in ('lines','branches'):
        result=data['totals'][kind]
        require(type(result['covered']) is int and type(result['count']) is int
                and 0 <= result['covered'] <= result['count'] and result['count'] > 0
                and math.isclose(result['percent'], 100*result['covered']/result['count'], abs_tol=1e-9),
                'wrong bounded-runtime coverage totals')
    return data['totals']
