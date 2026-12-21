"""Validate the paired storage/active-extent study before reporting it."""
from pathlib import Path
import re
from statistics import median

from boundary_bench import ACCEPTED, digest, parse_output
from saxpy_padding_study import CASES, VARIANTS, MODES, REPEATS, ROUNDS, SOURCES, expected, flags, plan, source, static_counts


def need(condition, detail):
    if not condition:
        raise ValueError('SAXPY padding control: '+detail)


def sha(value, size=64):
    return isinstance(value,str) and re.fullmatch(r'[0-9a-f]{%d}' % size,value) is not None


def sample(row):
    need(type(row.get('returncode')) is int and row['returncode']==0 and row.get('stderr')=='',
         'unsuccessful process')
    need(type(row.get('wall_ns')) is int and row['wall_ns']>0, 'wall time')
    try:
        kernel=parse_output(row['stdout'].encode('ascii'),expected())
    except (KeyError,AttributeError,UnicodeError,ValueError) as exc:
        raise ValueError('SAXPY padding control: full output and sentinel') from exc
    need(row.get('kernel_seconds')==kernel,'kernel time')
    return float(kernel)


def validate(data,root=Path('.')):
    need(type(data.get('schema')) is int and data['schema']==1 and data.get('accepted')==ACCEPTED
         and data.get('repeats')==REPEATS and data.get('rounds')==ROUNDS and data.get('warmups')==1,
         'provenance')
    for key in ('revision','compiler_revision'):
        need(sha(data.get(key),40),'revision')
    for key in ('compiler_sha256','reference_sha256','runtime_sha256'):
        need(sha(data.get(key)),'compiler/runtime hash')
    need(data.get('sources')=={p:digest((root/p).read_bytes()) for p in SOURCES},'source hashes')
    host=data.get('host',{})
    need(type(host.get('core')) is int and host['core'] in host.get('allowed_cpus',[])
         and isinstance(host.get('cpu'),str) and host['cpu']
         and str(host.get('llvm','')).startswith('18.'),'host')
    cases=data.get('cases',[])
    inventory=[(v,label) for v in VARIANTS for label,_,_ in CASES]
    need([(r.get('variant'),r.get('label')) for r in cases]==inventory,'case inventory')
    results={}
    for row,(v,label) in zip(cases,inventory):
        need(row.get('source_sha256')==digest(source(label,v).encode()),'program hash')
        need(sha(row.get('reference_sha256')),'accepted executable hash')
        sample(row.get('reference',{}))
        modes=row.get('modes',[])
        need([r.get('mode') for r in modes]==list(MODES),'mode inventory')
        for m,k in zip(modes,MODES):
            need(m.get('flags')==flags(label,v,k) and sha(m.get('binary_sha256')),'mode flags or executable')
            for artifact in ('llvm','asm','remarks'):
                body=m.get(artifact)
                need(isinstance(body,str) and m.get(artifact+'_sha256')==digest(body.encode()),'raw '+artifact)
            need(m['llvm'] and m['asm'],'missing code')
            need(m.get('counts')==static_counts(m['llvm'],m['asm']),'static counts')
            results[v,label,k]=dict(kernel=[],wall=[],counts=m['counts'])
    order=[(round_id,i,*triple) for round_id in range(-1,ROUNDS) for i,triple in enumerate(plan(round_id))]
    observations=data.get('observations',[])
    need([(r.get('round'),r.get('position'),r.get('variant'),r.get('label'),r.get('mode'))
          for r in observations]==order,'observation inventory/order')
    for row,(_,_,v,label,mode) in zip(observations,order):
        k=sample(row)
        if row['round']>=0:
            results[v,label,mode]['kernel'].append(k)
            results[v,label,mode]['wall'].append(row['wall_ns'])
    return {k:dict(kernel_median=median(r['kernel']),kernel_min=min(r['kernel']),kernel_max=max(r['kernel']),
                   wall_median_ns=median(r['wall']),counts=r['counts']) for k,r in results.items()}
