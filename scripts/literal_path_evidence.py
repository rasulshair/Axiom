"""Collect and audit literal-path regression results without counting reruns."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
BASE = '5fde18b3dd18f3db163963c0b032c83b144194d2'
ROUTES = ('direct', 'graph')
MODES = ('native', 'll', 's', 'o')
SCENARIOS = ('output-only', 'temp-only', 'combined', 'control')
KEYS = list(itertools.product(ROUTES, MODES, SCENARIOS))
OLD = hashlib.sha256(b'previous file').hexdigest()


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def need(ok, message):
    if not ok:
        raise ValueError('literal path regression: ' + message)


def rows_from(output):
    return [json.loads(line) for line in output.splitlines() if line.startswith('{"cleaned":')]


def check_rows(rows, baseline=False):
    need([(r['route'],r['mode'],r['scenario']) for r in rows] == KEYS, 'observation inventory')
    refs = {}
    failures = 0
    for r in rows:
        route, mode, scenario = (r[k] for k in ('route','mode','scenario'))
        native = mode == 'native'
        need(r['cleaned'] is True and r['stdout'] == '' and
             r['permissions'] == (0o700 if native else 0o600), 'cleanup and permission ceiling')
        reference = r['reference_sha256']
        need(re.fullmatch(r'[0-9a-f]{64}', reference) and
             refs.setdefault((route,mode),reference) == reference, 'ordinary-path reference')
        failed = baseline and (scenario in ('output-only','combined') or
                               (native and scenario=='temp-only'))
        if failed:
            failures += 1
            error = ('temporary object' if native and scenario != 'output-only' else
                     'cannot create temporary executable' if native else 'cannot open output')
            want = ('input.ax:1:1: error: '+error+': No such file or directory\n'
                    'fn main() -> i64 { print(42); return 0; }\n^\n')
            need(r['returncode']==1 and r['sha256']==OLD and r['stderr']==want and
                 r['native'] is None, 'missing real baseline failure')
        else:
            want = dict(status=0,stdout='42\n',stderr='') if native else None
            need(r['returncode']==0 and r['stderr']=='' and r['sha256']==reference and
                 r['native']==want, 'candidate or control output')
    return failures,refs


def validate(record, detail, root=ROOT):
    need(record.get('schema')==1 and record.get('baseline')==BASE and
         record.get('test_sha256')==digest(root/'tests/literal_temp_paths.py'), 'provenance')
    red,green=record['baseline_run'],record['candidate_run']
    need(all(re.fullmatch(r'[0-9a-f]{64}', run['compiler_sha256']) for run in (red,green)) and
         red['compiler_sha256']!=green['compiler_sha256'] and red['returncode']==1 and
         'AssertionError:' in red['stderr'] and green['returncode']==0 and
         green['stderr']=='', 'red/green disposition')
    failures,oldrefs=check_rows(rows_from(red['stdout']),baseline=True)
    _,newrefs=check_rows(rows_from(green['stdout']))
    need(oldrefs==newrefs, 'baseline/candidate artifact identity')
    check_rows(rows_from(detail))
    return failures,len(KEYS)


def collect(baseline,candidate):
    record=dict(schema=1,baseline=BASE,test_sha256=digest(ROOT/'tests/literal_temp_paths.py'))
    for label,path in [('baseline_run',baseline),('candidate_run',candidate)]:
        p=subprocess.run([sys.executable,'tests/literal_temp_paths.py',path.resolve()],cwd=ROOT,
                         capture_output=True,text=True,timeout=180)
        record[label]=dict(compiler_sha256=digest(path),returncode=p.returncode,
                           stdout=p.stdout,stderr=p.stderr.replace(str(ROOT),'.'))
    validate(record,record['candidate_run']['stdout'])
    return record


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('baseline',type=Path)
    parser.add_argument('candidate',type=Path)
    parser.add_argument('output',type=Path)
    a=parser.parse_args()
    if a.output.exists():
        parser.error('choose an unused destination')
    record=collect(a.baseline,a.candidate)
    a.output.write_text(json.dumps(record,indent=2)+'\n')
