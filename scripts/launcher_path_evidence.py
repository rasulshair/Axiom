"""Validate the historical launcher-path regression and current live checks."""
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
PIN = ('a8aeb6aa182b64e7d685e76d210623954b9a42b9f6b59fb5ab5e0ebe3150dc7b',
       'ca71a5c1058e82b2ee45f45daf839cac0191d4a640f4b5d6866179fe9db3708a')
COMPILER = '26639f52c785d7ec3e2bd062569bb09af4d7f405488f713baa035d0067e3816f'
SOURCE = '8b1f54c34c163de63bf2ec939b17b82822b9aa1d396063ff2d0824f1ff3f1180'
TEST = '603bda1fcca1772b98ac2e6d230e9e8c4af300559fa65dca17d57d4f1238b8d4'
PATHS = ('axc','./axc','compiler directory/axc','absolute')
MODES = (('check',[]),('run',['-O3']),('run',['-O3','--via-ir','--ir-cprop','--ir-dse']))
EXPECTED = '1000000000004\n5\n'


def observations(record, expected, red=False):
    rows = record.get('observations',[])
    want = []
    for path in PATHS:
        for mode,flags in MODES:
            missing = red and path=='axc'
            error = ('./axiom: line 140: exec: axc: not found\n' if mode=='check' else
                     './axiom: line 149: axc: command not found\n') if missing else ''
            want.append(dict(path=path,mode=mode,flags=flags,status=127 if missing else 0,
                             stdout='' if missing or mode=='check' else expected,stderr=error,passed=not missing))
    if rows != want or any(type(row['status']) is not int or type(row['passed']) is not bool for row in rows):
        raise ValueError('launcher path observations incomplete or incorrect')
    return rows


def validate(red, green, red_log, green_log, detail, root=ROOT):
    for idx,(record,log) in enumerate(((red,red_log),(green,green_log))):
        if (record.get('launcher_sha256'),record.get('compiler_sha256'),record.get('source_sha256'),
                record.get('tests_sha256')) != (PIN[idx],COMPILER,SOURCE,TEST):
            raise ValueError('launcher path historical provenance mismatch')
        rows = observations(record, EXPECTED, red=not idx)
        lines = [' '.join((r['path'],r['mode'],*r['flags'],'PASS' if r['passed'] else 'FAIL')) for r in rows]
        lines.append('PASS explicit compiler paths resolve relative to caller' if idx else
                     'FAIL explicit compiler path resolution')
        if log != '\n'.join(lines)+'\n':
            raise ValueError('launcher path log mismatch')
    live = [json.loads(line) for line in detail.splitlines() if line.startswith('{"kind": "launcher-path"')]
    digest = lambda name: hashlib.sha256((root/name).read_bytes()).hexdigest()
    if (len(live)!=1 or live[0].get('launcher_sha256')!=digest('axiom') or
            live[0].get('source_sha256')!=digest('examples/variance.ax') or
            live[0].get('tests_sha256')!=digest('tests/launcher_path.py') or
            not re.fullmatch(r'[0-9a-f]{64}',live[0].get('compiler_sha256',''))):
        raise ValueError('launcher path missing current live check or wrong provenance')
    observations(live[0],(root/'examples/variance.out').read_text())
    if 'Bare relative AXIOM_AXC uses relocated installed compiler PASS' not in detail.splitlines():
        raise ValueError('launcher path missing relocated install check')
    return sum(not row['passed'] for row in red['observations']),len(green['observations'])
