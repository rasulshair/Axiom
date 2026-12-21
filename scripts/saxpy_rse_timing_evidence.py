"""Reject partial, mismatched or unbalanced timed observations."""
import gzip
import json
from pathlib import Path
from statistics import median

from boundary_bench import digest, parse_output
from saxpy_rse_timing import CASES, ROUNDS, SOURCES, order
from saxpy_store_evidence import sha
from saxpy_store_study import expected, mode_flags, source


def need(condition, detail):
    if not condition:
        raise ValueError('SAXPY RSE timing: '+detail)


def validate(data, shape, root=Path('.')):
    need(type(data.get('schema')) is int and data['schema']==1
         and data.get('rounds')==ROUNDS and data.get('warmups')==1,'protocol')
    need(sha(data.get('revision'),40),'base revision')
    need(data.get('shape_sha256')==digest(shape),'shape hash')
    raw=json.loads(gzip.decompress(shape))
    need(data.get('compiler_sha256')==raw['compiler_sha256']
         and data.get('runtime_sha256')==raw['runtime_sha256'],'compiler/runtime hash')
    need(data.get('sources')=={p:digest((root/p).read_bytes()) for p in SOURCES},'source hashes')
    host=data.get('host',{})
    need(type(host.get('core')) is int and host['core'] in host.get('allowed_cpus',[])
         and isinstance(host.get('cpu'),str) and host['cpu']
         and str(host.get('llvm','')).startswith('18.'),'recorded host')
    history={(r['variant'],r['a_store'],r['b_store']):r for r in raw['rows']}
    cases=data.get('cases',[])
    need([(r.get('variant'),r.get('a_store'),r.get('b_store')) for r in cases]==list(CASES)
         and all(type(r['a_store']) is bool and type(r['b_store']) is bool for r in cases),'case inventory')
    matched={}
    for row,key in zip(cases,CASES):
        v,a,b=key
        need(row.get('source_sha256')==digest(source(v,a,b).encode()),'program hash')
        modes=row.get('modes',[])
        need([m.get('enabled') for m in modes]==[False,True]
             and all(type(m['enabled']) is bool for m in modes),'switch inventory')
        for m,prior in zip(modes,history[key]['modes']):
            need(m['enabled']==prior['enabled'] and m.get('binary_sha256')==prior['binary_sha256']
                 and m.get('flags')==[*mode_flags(v,'slp'),*(['--ir-array-rse'] if m['enabled'] else [])],
                 'matched executable or flags')
        matched[key]=modes[0]['binary_sha256']==modes[1]['binary_sha256']
    planned=[(k,i,*pair) for k in range(-1,ROUNDS) for i,pair in enumerate(order(k))]
    observations=data.get('observations',[])
    need([(r.get('round'),r.get('position'),r.get('variant'),r.get('a_store'),r.get('b_store'),r.get('enabled'))
          for r in observations]==planned,'observation inventory/order')
    samples={(*case,enabled):{'kernel':[],'wall':[]} for case in CASES for enabled in (False,True)}
    for row,(_,_,v,a,b,enabled) in zip(observations,planned):
        need(type(row['enabled']) is bool and type(row['a_store']) is bool and type(row['b_store']) is bool,
             'typed observation')
        need(type(row.get('returncode')) is int and row['returncode']==0 and row.get('stderr')=='',
             'unsuccessful process')
        need(type(row.get('wall_ns')) is int and row['wall_ns']>0,'wall time')
        try:
            value=parse_output(row['stdout'].encode('ascii'),expected())
        except (KeyError,AttributeError,UnicodeError,ValueError) as exc:
            raise ValueError('SAXPY RSE timing: full output or elapsed') from exc
        need(row.get('kernel_seconds')==value,'kernel time mismatch')
        if row['round']>=0:
            group=samples[v,a,b,enabled]
            group['kernel'].append(float(value))
            group['wall'].append(row['wall_ns'])
    result={}
    for key in CASES:
        baseline,candidate=(samples[(*key,enabled)] for enabled in (False,True))
        ratios=[b/a for a,b in zip(baseline['kernel'],candidate['kernel'])]
        result[key]=dict(same_binary=matched[key],paired_median=median(ratios),
                         paired_min=min(ratios),paired_max=max(ratios),
                         off_median=median(baseline['kernel']),on_median=median(candidate['kernel']),
                         off_min=min(baseline['kernel']),off_max=max(baseline['kernel']),
                         on_min=min(candidate['kernel']),on_max=max(candidate['kernel']),
                         off_wall=median(baseline['wall']),on_wall=median(candidate['wall']))
    return result
