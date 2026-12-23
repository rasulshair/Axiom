"""Validate a measured matched stencil record.

This module does not create observations. It rejects an incomplete campaign,
raw-output mismatch, wrong binary, or invalid ordering before summarizing.
"""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
import math
import re
from pathlib import Path
import statistics
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'bench'))
from stencil_profitability_shape import source as expected_source


def digest(data):
    return hashlib.sha256(data).hexdigest()


def oracle(n,unknown):
    v=[2*(i%7-3)+int(unknown) for i in range(n)]
    v[0]+=2
    for _ in range(6):
        v=[4*v[0]]+[v[i-1]+2*v[i]+v[i+1] for i in range(1,n-1)]+[4*v[-1]]
    return ''.join(f'{x}\n' for x in v).encode()


def orientation(cases,round_id):
    offset=(round_id+1)%len(cases)
    for name in cases[offset:]+cases[:offset]:
        for enabled in ((False,True) if (round_id+cases.index(name))%2==0 else (True,False)):
            yield name,enabled


def need(ok,message):
    if not ok:
        raise ValueError(message)


def sha(value,length=64):
    return isinstance(value,str) and re.fullmatch(r'[0-9a-f]{'+str(length)+'}',value) is not None


def campaign_host(archive):
    need(sha(archive.get('base_revision'),40),'timed revision')
    try:
        stamp=datetime.fromisoformat(archive['utc'])
    except (KeyError,TypeError,ValueError) as error:
        raise ValueError('campaign timestamp') from error
    need(stamp.utcoffset()==timezone.utc.utcoffset(None),'campaign timestamp must be UTC')
    host=archive.get('host')
    need(isinstance(host,dict),'campaign host')
    need(all(isinstance(host.get(k),str) and host[k].strip() for k in
             ('cpu','os','python','numpy','clang','llvm','hyperfine')),'host provenance')
    need(re.fullmatch(r'18\.1\.[0-9]+',host['llvm']) and
         re.search(r'\b'+re.escape(host['llvm'])+r'\b',host['clang']),'host toolchain')
    allowed=host.get('allowed_cpus')
    need(isinstance(allowed,list) and allowed and
         all(type(x) is int and x>=0 for x in allowed) and len(set(allowed))==len(allowed) and
         type(host.get('core')) is int and host['core'] in allowed,'host affinity')
    want={k:'1' for k in ('OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','BLIS_NUM_THREADS')}
    need(host.get('threads')==want,'host thread controls')


def verify_plan(shape):
    need(shape.get('schema')==1 and shape.get('accepted')=='d0daefdde1502682b19a494c4e697a227745a6b8',
         'accepted provenance')
    need(all(re.fullmatch(r'[0-9a-f]{64}',shape.get(k,'')) for k in
             ('compiler_sha256','reference_sha256','runtime_sha256')) and
         re.fullmatch(r'[0-9a-f]{40}',shape.get('verified_base','')),'binary and revision provenance')
    cases=[r['case'] for r in shape['rows']]
    need(cases==['tail65','heap8193','runtime257'],'case inventory')
    need([(r['n'],r['unknown'],r['graph_removed']) for r in shape['rows']]==[(65,False,1),(8193,False,1),(257,True,0)],'case semantics')
    for name in cases:
        first=[next(enabled for case,enabled in orientation(cases,k) if case==name) for k in range(10)]
        need(first.count(True)==first.count(False)==5,'orientation balance')
    for row in shape['rows']:
        need(row['source']==expected_source(row['case'],row['n'],row['unknown']),'source generator identity')
        need(digest(row['source'].encode())==row['source_sha256'] and
             digest(oracle(row['n'],row['unknown']))==row['expected_sha256'],'shape source/oracle')
        llvm=row['llvm']
        need([m['enabled'] for m in llvm]==[False,True],'LLVM mode inventory')
        for m in llvm:
            need(digest(m['text'].encode())==m['sha256'] and
                 len(re.findall(r'(?m)^\s+store (?:double|<\d+ x double>)(?=\s)',m['text']))==m['stores'],
                 'raw LLVM hash/store sites')
        need(row['identical_llvm']==(llvm[0]['text']==llvm[1]['text']),'LLVM equality')
        need(llvm[0]['stores']-llvm[1]['stores']==row['graph_removed'],'LLVM store difference')
        need((row['native'][2]['binary_sha256']==row['native'][3]['binary_sha256'])==row['unknown'],
             'identical-binary negative control')
        need([r['mode'] for r in row['native']]==['accepted','direct','graph-off','graph-on'] and
             all(r['output_sha256']==row['expected_sha256'] and sha(r.get('binary_sha256')) and r['cells']==row['n'] and r['timer_field_valid'] is True for r in row['native']),
             'native preflight identity')
    return cases


def verify(shape_bytes,archive):
    shape=json.loads(shape_bytes)
    cases=verify_plan(shape)
    need(archive.get('schema')==1 and archive.get('shape_sha256')==digest(shape_bytes) and
         archive.get('compiler_sha256')==shape['compiler_sha256'] and archive.get('runtime_sha256')==shape['runtime_sha256'],
         'campaign provenance')
    campaign_host(archive)
    need(archive.get('rounds')==10 and archive.get('warmups')==1 and isinstance(archive.get('host'),dict) and
         archive['host'].get('core') in archive['host'].get('allowed_cpus',[]),
         'campaign protocol')
    cohort=archive.get('cases')
    need(isinstance(cohort,list) and [r.get('case') for r in cohort]==cases,'timed cohort')
    for source,case in zip(shape['rows'],cohort):
        need(case.get('source_sha256')==source['source_sha256'] and case.get('expected_sha256')==source['expected_sha256'] and
             case.get('n')==source['n'] and case.get('unknown')==source['unknown'],'timed source identity')
        modes=case.get('modes')
        need(isinstance(modes,list) and [m.get('enabled') for m in modes]==[False,True],'timed flags')
        for m in modes:
            enabled=m['enabled']
            mode='graph-on' if enabled else 'graph-off'
            prior=next(r for r in source['native'] if r['mode']==mode)
            want=['-O3','--via-ir']+(['--ir-array-rse'] if enabled else [])
            need(type(enabled) is bool and m.get('flags')==want and m.get('binary_sha256')==prior['binary_sha256'],
                 'exact timed binary')
    schedule=[(round_id,pos,name,enabled) for round_id in range(-1,10)
              for pos,(name,enabled) in enumerate(orientation(cases,round_id))]
    rows=archive.get('observations')
    need(isinstance(rows,list) and [(r.get('round'),r.get('position'),r.get('case'),r.get('enabled'))
         for r in rows]==schedule,'missing/reordered paired observations')
    oracles={r['case']:oracle(r['n'],r['unknown']) for r in shape['rows']}
    for row in rows:
        need(type(row.get('returncode')) is int and row['returncode']==0 and row.get('stderr')=='' and
             isinstance(row.get('stdout'),str) and type(row.get('wall_ns')) is int and row['wall_ns']>0,
             'execution disposition')
        elapsed,body=row['stdout'].encode().split(b'\n',1)
        seconds=float(elapsed)
        need(math.isfinite(seconds) and seconds>=0 and seconds==row.get('initialization_plus_sweeps_seconds') and
             body==oracles[row['case']],'raw timer or full-output oracle')
        need(seconds<=row['wall_ns']/1e9,'timer exceeds process')
    summaries=[]
    for case in cohort:
        name=case['case']
        same=case['modes'][0]['binary_sha256']==case['modes'][1]['binary_sha256']
        stats=[]
        for enabled in (False,True):
            samples=[r for r in rows if r['case']==name and r['enabled']==enabled and r['round']>=0]
            need(len(samples)==10,'sample count')
            kernel=[r['initialization_plus_sweeps_seconds'] for r in samples]
            wall=[r['wall_ns'] for r in samples]
            stats.append(dict(enabled=enabled,init_sweeps_median_s=statistics.median(kernel),
                              init_sweeps_min_s=min(kernel),init_sweeps_max_s=max(kernel),
                              wall_median_ns=statistics.median(wall),wall_min_ns=min(wall),wall_max_ns=max(wall)))
        # Pair within each measured round; never derive paired differences
        # from independent marginal medians or count the warmup.
        deltas=[]
        for round_id in range(10):
            pair={r['enabled']:r['initialization_plus_sweeps_seconds'] for r in rows
                  if r['case']==name and r['round']==round_id}
            need(set(pair)=={False,True},'paired sample')
            deltas.append(pair[True]-pair[False])
        summaries.append(dict(case=name,identical_binary_noise_control=same,modes=stats,
                              paired_delta=dict(count=len(deltas),median_s=statistics.median(deltas),
                                                min_s=min(deltas),max_s=max(deltas))))
    return summaries


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('shape',type=Path)
    parser.add_argument('--archive',type=Path)
    args=parser.parse_args()
    if args.archive:
        result=verify(args.shape.read_bytes(),json.loads(gzip.decompress(args.archive.read_bytes())))
        print(json.dumps(result,indent=2))
    else:
        print('Validated preflight identities and balanced ten-round order only:',verify_plan(json.loads(args.shape.read_text())))
