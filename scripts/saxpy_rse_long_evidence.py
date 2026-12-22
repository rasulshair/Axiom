"""Validate longer-repeat paired observations and their exact code shapes."""
from pathlib import Path
from statistics import median

from boundary_bench import ACCEPTED, digest, parse_output
from saxpy_padding_study import static_counts
from saxpy_rse_long import CASES, REPEATS, ROUNDS, SHORT, SOURCES, expected, order, program
from saxpy_store_evidence import body, sha
from saxpy_store_study import mode_flags


def need(condition, detail):
    if not condition:
        raise ValueError('long SAXPY RSE: '+detail)


def observation(row):
    need(type(row.get('returncode')) is int and row['returncode']==0 and row.get('stderr')=='',
         'native process')
    need(type(row.get('wall_ns')) is int and row['wall_ns']>0, 'wall time')
    try:
        elapsed = parse_output(row['stdout'].encode('ascii'), expected())
    except (KeyError, AttributeError, UnicodeError, ValueError) as error:
        raise ValueError('long SAXPY RSE: expected full numerical output and elapsed time') from error
    need(row.get('kernel_seconds')==elapsed, 'kernel time mismatch')
    return float(elapsed)


def validate(data, short, root=Path('.')):
    need(data.get('schema')==1 and data['accepted']==ACCEPTED and data.get('repeats')==REPEATS
         and data.get('short_repeats')==SHORT and data.get('rounds')==ROUNDS
         and data.get('warmups')==1 and sha(data.get('revision'),40), 'protocol')
    need(all(sha(data.get(k)) for k in ('compiler_sha256','runtime_sha256','reference_sha256')),
         'tool hashes')
    need(data.get('sources')=={p:digest((root/p).read_bytes()) for p in SOURCES}, 'source hashes')
    need(data['compiler_sha256']==short['compiler_sha256']
         and data['runtime_sha256']==short['runtime_sha256']
         and data['host']['cpu']==short['host']['cpu']
         and data['host']['core']==short['host']['core']
         and data['host']['llvm']==short['host']['llvm'], 'matched short control')
    host=data['host']
    need(type(host.get('core')) is int and host['core'] in host['allowed_cpus']
         and isinstance(host.get('cpu'),str) and host['cpu']
         and str(host.get('llvm','')).startswith('18.'), 'host')
    cases=data['cases']
    need([(c['variant'],c['a_store'],c['b_store']) for c in cases]==list(CASES)
         and all(type(c['a_store']) is bool and type(c['b_store']) is bool for c in cases),
         'case inventory')
    matched, shapes = {}, {}
    for c,key in zip(cases,CASES):
        v,a,b=key
        need(c['source_sha256']==digest(program(v,a,b).encode()), 'program hash')
        reference=c['reference']
        need(sha(reference.get('binary_sha256')) and reference.get('flags')==mode_flags(v,'direct'),
             'accepted binary and flags')
        observation(reference)
        modes=c['modes']
        need([m['enabled'] for m in modes]==[False,True]
             and all(type(m['enabled']) is bool for m in modes), 'switch inventory')
        for m in modes:
            need(sha(m.get('binary_sha256')) and m.get('flags')==[*mode_flags(v,'slp'),
                 *(['--ir-array-rse'] if m['enabled'] else [])], 'candidate binary and flags')
            counts=static_counts(body(m,'llvm'),body(m,'asm'))
            need(m.get('counts')==counts, 'code shape')
            shapes[*key,m['enabled']]=counts
        matched[key]=modes[0]['binary_sha256']==modes[1]['binary_sha256']
    planned=[(r,i,*k) for r in range(-1,ROUNDS) for i,k in enumerate(order(r))]
    rows=data['observations']
    need([(r['round'],r['position'],r['variant'],r['a_store'],r['b_store'],r['enabled'])
          for r in rows]==planned and all(type(r[k]) is bool for r in rows for k in
                                         ('a_store','b_store','enabled')), 'paired order')
    samples={(*c,e):[] for c in CASES for e in (False,True)}
    walls={k:[] for k in samples}
    for row, (r,_,v,a,b,e) in zip(rows,planned):
        elapsed=observation(row)
        if r>=0:
            samples[v,a,b,e].append(elapsed)
            walls[v,a,b,e].append(row['wall_ns'])
    out={}
    for key in CASES:
        off,on=(samples[*key,e] for e in (False,True))
        ratios=[b/a for a,b in zip(off,on)]
        out[key]=dict(same_binary=matched[key], off=median(off), on=median(on),
                      ratio=median(ratios), ratio_range=[min(ratios),max(ratios)],
                      off_range=[min(off),max(off)],on_range=[min(on),max(on)],
                      off_wall=median(walls[*key,False]),on_wall=median(walls[*key,True]),
                      off_shape=shapes[*key,False],on_shape=shapes[*key,True])
    return out
