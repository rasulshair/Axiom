"""Validate raw composed-proof observations and their independent installation provenance."""
from datetime import datetime
import gzip
import json
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from ir_array_rse_composed import ACCEPTED,ROUTES,SOURCES,digest,file_hash,inputs,graph_proof


def need(ok,message):
    if not ok:raise ValueError('composed array RSE: '+message)


def sha(value,n=64):
    return isinstance(value,str) and re.fullmatch(f'[0-9a-f]{{{n}}}',value)


def validate(data,root=ROOT,detail=None):
    root=Path(root);evidence=root/'metrics/verification'
    p_file=evidence/'ubuntu-20261230-rse-composed-provenance.json'
    p=json.loads(p_file.read_text());old=json.loads((evidence/'ubuntu-20261230-multi-dispatch-provenance.json').read_text())
    reference_log=gzip.decompress((evidence/'ubuntu-20261230-rse-v1-reference-build.log.gz').read_bytes())
    candidate_log=(evidence/'ubuntu-20261230-multi-dispatch-install.log').read_bytes()
    need(data.get('schema')==1 and datetime.fromisoformat(data['utc']).utcoffset() is not None and
         data.get('provenance')==p and data.get('provenance_sha256')==file_hash(p_file) and p.get('schema')==1 and
         p['reference_revision']==ACCEPTED and sha(p['reference_tree'],40) and
         p['candidate_revision']==old['compiler_revision'] and p['candidate_tree']==old['compiler_tree'] and
         p['candidate_sha256']==old['compiler_sha256'] and
         p['reference_install_log_sha256']==digest(reference_log) and
         p['candidate_install_log_sha256']==digest(candidate_log)==old['install_log_sha256'],
         'installation provenance')
    for role,log,paths in (('reference',reference_log,('/work/evidence/dec30-rse-v1-reference-install/bin/axc','/work/evidence/dec30-rse-v1-reference-install/bin/libaxiom_rt.a')),
                           ('candidate',candidate_log,('dec30-multi-parallel-install/bin/axc','dec30-multi-parallel-install/bin/libaxiom_rt.a'))):
        for key,path in zip((role+'_sha256',role+'_runtime_sha256'),paths):
            need(sha(p[key]) and f'{p[key]}  {path}' in log.decode().splitlines(),'installation provenance')
    need('18.1.' in data['compiler_version'] and '18.1.' in data['reference_version'] and
         data['sources']=={s:file_hash(root/s) for s in SOURCES},'source provenance')
    expected=inputs();rows=data['rows'];need([r['name'] for r in rows]==list(expected),'case inventory')
    count=traps=0
    for row in rows:
        source,removed,result=expected[row['name']]
        need(row['source_sha256']==digest(source) and row['removed']==removed,'case identity')
        need(all(isinstance(row[k],str) and 'fn main -> i64' in row[k] and row[k+'_sha256']==digest(row[k])
                 for k in ('before','after')),'graph fingerprint')
        need(graph_proof(row['before'],row['after'],removed),'composed store/check inventory')
        need([o['route'] for o in row['observations']]==list(ROUTES),'route inventory')
        for obs in row['observations']:
            route=obs['route'];need(obs['flags']==ROUTES[route],'flags')
            need(type(obs['result'][0]) is int and tuple(obs['result'])==result and sha(obs['binary_sha256']),'native oracle')
            if route in ('without_rse','with_rse'):
                raw=obs['raw_ir'];need(isinstance(raw,str) and raw and obs['ir_sha256']==digest(raw) and re.search(r'^define .*@main\(',raw,re.M) and '@ax_team_run(' not in raw,'LLVM fingerprint')
            else:need('raw_ir' not in obs and 'ir_sha256' not in obs,'route inventory')
            count+=1;traps+=result[0]==2
    if detail is not None:
        observed=re.findall(r'^PASS (\S+) composed proof, preserved checks and exact native outputs$',detail,re.M)
        need(observed==list(expected),'live composed test results')
    return len(rows),count,traps
