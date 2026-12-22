"""Check actual inspection stream failures and ordinary output identity."""
import hashlib
from pathlib import Path
import re

PASS = ('Inspect stdout: seven dumps, version and large output report write errors; '
        'silent check and source diagnostics retained PASS')
DUMPS = ('--dump-tokens','--dump-ast','--dump-typed','--dump-opt','--dump-ir',
         '--dump-liveness','--dump-parallel')
CASES = [(mode,['source.ax',mode]) for mode in DUMPS] + [
    ('version',['--version']), ('large',['large.ax','--dump-tokens']),
    ('check',['source.ax','--check']), ('invalid',['invalid.ax','--dump-ir'])]
FIXTURES = {
    'source.ax': 'fn main()->i64 { let mut a:[f64;4]; for i in 0..4 { a[i]=i as f64; } print(a[3]); return 0; }\n',
    'large.ax': 'fn main()->i64 {\n'+'print(42);\n'*1024+'return 0; }\n',
    'invalid.ax': 'fn main()->i64 { print(missing); return 0; }\n'
}


def validate(record, detail, root=Path('.')):
    def need(ok, why):
        if not ok:
            raise ValueError('inspection stdout evidence: '+why)

    def digest(data):
        return hashlib.sha256(data).hexdigest()

    def hexdigest(v,n=64):
        return isinstance(v,str) and re.fullmatch('[0-9a-f]{'+str(n)+'}',v) is not None

    need(isinstance(record,dict) and type(record.get('schema')) is int and record['schema']==1 and
         hexdigest(record.get('baseline_revision'),40) and
         all(hexdigest(record.get(k)) for k in ('baseline_sha256','candidate_sha256',
             'baseline_driver_sha256','candidate_driver_sha256')) and
         record['baseline_sha256']!=record['candidate_sha256'] and
         record['baseline_driver_sha256']!=record['candidate_driver_sha256'] and
         record.get('test_sha256')==digest((root/'tests/dump_output.py').read_bytes()),'source/compiler identity')
    red,green=record.get('red_test'),record.get('green_test')
    need(isinstance(red,dict) and red.get('returncode')==1 and
         isinstance(red.get('log'),str) and "AssertionError: (('source.ax', '--dump-tokens'), 0, b'')" in red['log'],
         'baseline red test')
    need(isinstance(green,dict) and green.get('returncode')==0 and green.get('log')==PASS+'\n' and
         detail.splitlines().count(PASS)==1,'candidate green test')
    rows=record.get('rows')
    expected=[(case,args,compiler,destination) for case,args in CASES
              for compiler in ('baseline','candidate') for destination in ('pipe','full')]
    need(isinstance(rows,list) and all(isinstance(r,dict) for r in rows) and
         [(r.get('case'),r.get('args'),r.get('compiler'),r.get('destination')) for r in rows]==expected,
         'observation inventory')
    oracles={}
    false_success=0
    corrected=0
    for row in rows:
        case,compiler,destination=row['case'],row['compiler'],row['destination']
        fixture=None if case=='version' else digest(FIXTURES[row['args'][0]].encode())
        need(row.get('source_sha256')==fixture and type(row.get('returncode')) is int and
             isinstance(row.get('stderr'),str),'observation identity')
        data=(row['stdout_bytes'],row['stdout_sha256'])
        if destination=='full':
            need(data==(None,None),'ENOSPC destination was not captured')
        else:
            need(type(data[0]) is int and data[0]>=0 and hexdigest(data[1]),'captured stdout identity')
            if case in ('check','invalid'):
                need(data==(0,digest(b'')),'unexpected stream bytes')
        if case=='check':
            need(row['returncode']==0 and not row['stderr'],'silent check')
        elif case=='invalid':
            need(row['returncode']==1 and 'missing' in row['stderr'] and
                 'cannot write output' not in row['stderr'],'source diagnostic')
            need(row['stderr']==oracles.setdefault('invalid',row['stderr']),'changed source diagnostic')
        elif destination=='pipe':
            need(row['returncode']==0 and data[0]>0 and not row['stderr'],'ordinary output')
            if case=='large':
                need(data[0]>32768,'large output')
            need(data==oracles.setdefault(case,data),'ordinary bytes changed')
        elif compiler=='baseline':
            need(row['returncode']==0 and not row['stderr'],'baseline false success')
            false_success+=1
        else:
            need(row['returncode']==1 and row['stderr']=='axc: cannot write output\n','write error')
            corrected+=1
    return len(rows), false_success, corrected
