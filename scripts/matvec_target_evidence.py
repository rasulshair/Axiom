"""Validate explicit-target matvec controls without inferring a portable timing rule."""
import json
from pathlib import Path
from statistics import median

from boundary_bench import ACCEPTED, THREADS, digest, parse_output
from matvec_target_controls import (FAMILIES, LEVELS, MODES, ROUNDS, SAFETIES,
                                    SHAPES, SOURCES, TARGETS, counts, expected,
                                    flags, no_wide_registers, order, source, timed_region)
from saxpy_store_evidence import sha


def need(ok, detail):
    if not ok:
        raise ValueError('matvec target: ' + detail)


def key(row):
    return tuple(row['shape']), row['level'], row['target']


def filename(shape, level, target):
    return '-'.join(map(str, shape)) + f'-O{level}-{target}.json'


def chunks(manifest, folder):
    need([key(c) for c in manifest['cases']] ==
         [(s, l, t) for s in SHAPES for l in LEVELS for t in TARGETS],
         'chunk inventory')
    rows = []
    for chunk in manifest['cases']:
        name = filename(*key(chunk))
        need(chunk['name'] == name, 'chunk path')
        raw = (folder/name).read_bytes()
        need(digest(raw) == chunk['sha256'], 'chunk digest')
        cohort = json.loads(raw)
        need(all(key(row) == key(chunk) for row in cohort), 'chunk key')
        rows.extend(cohort)
    return {**manifest, 'rows': rows}


def load(path):
    return chunks(json.loads(path.read_bytes()), path.with_suffix(''))


def validate(data, root=Path('.')):
    need(data.get('schema') == 1 and data.get('accepted') == ACCEPTED
         and data.get('rounds') == ROUNDS and data.get('warmups') == 1
         and sha(data.get('compiler_revision'), 40)
         and data.get('compiler_revision') == data.get('runner_base_revision'), 'protocol')
    prior = json.loads((root/'metrics/verification/matvec-schedule.json').read_bytes())
    for field in ('compiler_sha256', 'reference_sha256', 'runtime_sha256',
                  'reference_runtime_sha256'):
        need(sha(data.get(field)) and data[field] == prior[field], 'compiler provenance')
    need(data['sources'] == {p:digest((root/p).read_bytes()) for p in SOURCES},
         'source hashes')
    host = data['host']
    need(type(host.get('core')) is int and host['core'] in host.get('allowed_cpus', [])
         and host.get('cpu') and 'avx2' in host.get('processor_flags', [])
         and host.get('threads') == THREADS and str(host.get('llvm', '')).startswith('18.'),
         'host')
    need([(*key(row), row['mode']) for row in data['rows']] ==
         [(s,l,t,m) for s in SHAPES for l in LEVELS for t in TARGETS for m in MODES],
         'mode inventory')
    positions = {(r,*k):i for r in range(-1,ROUNDS) for i,k in enumerate(order(r))}
    result = {}
    for row in data['rows']:
        shape, level, target = key(row)
        mode = row['mode']
        oracle = expected(*shape)
        need(row['source_sha256'] == digest(source(*shape).encode())
             and row['oracle_sha256'] == digest(oracle), 'source or oracle')
        need(row['flags'] == flags(shape,level,target,mode), 'target flags')
        need(all(sha(row[k]) for k in ('binary_sha256','llvm_sha256','asm_sha256')),
             'artifact digest')
        need(type(row['no_wide_registers']) is bool
             and (target != 'avx2' or row['no_wide_registers']), 'AVX2 register guard')
        if mode == 'cpp':
            need(row['remarks'] == row['timed_assembly'] == ''
                 and row['timed_counts'] is None and row['remarks_llvm_sha256'] is None,
                 'C++ emission fields')
        else:
            need(row['remarks_llvm_sha256'] == row['llvm_sha256']
                 and isinstance(row['remarks'],str)
                 and row['timed_assembly'] and row['timed_counts'] == counts(row['timed_assembly']),
                 'remarks or timed assembly')
            if target == 'avx2':
                need(no_wide_registers(row['timed_assembly']), 'AVX2 timed-region guard')
        samples = row['samples']
        need([(o['round'],o['position']) for o in samples] ==
             [(r,positions[r,shape,level,target,mode]) for r in range(-1,ROUNDS)],
             'sample inventory/order')
        kernel=[]
        for o in samples:
            need(type(o['returncode']) is int and o['returncode']==0 and o['stderr']==''
                 and type(o['wall_ns']) is int and o['wall_ns']>0, 'process result')
            try:
                elapsed=parse_output(o['stdout'].encode('ascii'),oracle)
            except (ValueError,UnicodeError,AttributeError) as exc:
                raise ValueError('matvec target: full numerical output/time') from exc
            need(elapsed==o['kernel_seconds'],'kernel time')
            if o['round']>=0:
                kernel.append(float(elapsed))
        result[shape,level,target,mode] = dict(median=median(kernel), kernels=kernel,
                                              binary=row['binary_sha256'],
                                              llvm=row['llvm_sha256'],asm=row['asm_sha256'],
                                              counts=row['timed_counts'])
    for s in SHAPES:
        for l in LEVELS:
            for t in TARGETS:
                for safety in SAFETIES:
                    a,d=(result[s,l,t,f+':'+safety] for f in ('accepted','direct'))
                    need(all(a[k]==d[k] for k in ('binary','llvm','asm')),
                         'accepted/direct baseline')
    return result


def audit_raw(folder):
    data=chunks(json.loads((folder/'manifest.json').read_bytes()),folder)
    result=validate(data,Path(__file__).resolve().parents[1])
    for row in data['rows']:
        ident=filename(*key(row)).removesuffix('.json')+'-'+row['mode'].replace(':','-')
        artifacts=folder/'artifacts'
        ir=(artifacts/(ident+'.ll')).read_bytes()
        asm=(artifacts/(ident+'.s')).read_bytes()
        remarks=(artifacts/(ident+'.remarks')).read_text()
        need(digest(ir)==row['llvm_sha256'] and digest(asm)==row['asm_sha256']
             and remarks==row['remarks'], 'raw emitted artifact')
        need(no_wide_registers(asm.decode())==row['no_wide_registers'], 'raw register guard')
        if row['mode']!='cpp':
            need(timed_region(asm.decode())==row['timed_assembly'],'raw timed region')
    for r in range(-1,ROUNDS):
        raw=json.loads((folder/f'round-{r}.json').read_bytes())
        want=[dict(shape=row['shape'],level=row['level'],target=row['target'],
                   mode=row['mode'],**row['samples'][r+1]) for row in data['rows']]
        want.sort(key=lambda x:x['position'])
        need(raw==want,'raw checkpoint mismatch')
    return result


def report(data,root=Path('.')):
    result=validate(data,root)
    lines=['','## Explicit-target rectangular matvec controls','',
           'Two existing shapes, O2/O3, native and explicit AVX2, checked and unchecked '
           'paths. Each of the 120 configurations was compiled once before timing; eleven '
           'interleaved native executions (one warmup) checked the complete independent oracle. '
           'Axiom explicit AVX2 uses generic x86-64 plus AVX2; C++ uses x86-64 with AVX2 '
           'enabled and AVX-512F explicitly disabled. This is a same-run target comparison, '
           'not a controlled comparison of two physical CPU models.','',
           '|Shape|Level|Safety|Native direct µs|Native cleanup µs|Native cleanup/direct|AVX2 direct µs|AVX2 cleanup µs|AVX2 cleanup/direct|',
           '|---|---|---|---:|---:|---:|---:|---:|---:|']
    ratios={t:[] for t in TARGETS}
    for s in SHAPES:
        for l in LEVELS:
            for safety in SAFETIES:
                cells=[]
                for t in TARGETS:
                    d,c=(result[s,l,t,f+':'+safety]['median'] for f in ('direct','clean'))
                    ratios[t].append(c/d)
                    cells += [f'{d*1e6:.3f}',f'{c*1e6:.3f}',f'{c/d:.3f}×']
                lines.append(f'|{s[0]}×{s[1]}|O{l}|{safety}|'+ '|'.join(cells)+'|')
    lines+=['',*(f'{t}: cleanup/direct median ratios span {min(v):.3f}–{max(v):.3f}× '
                 f'({sum(x>1 for x in v)}/{len(v)} rows slower).' for t,v in ratios.items()),
            '', 'Prior native results remain in the schedule report above; the explicit-target '
            'controls do not reproduce the earlier CPU model. Timing is sample-specific, '
            'not causal attribution to vector width or evidence for choosing a default.',
            '', '|33×31 O3 checked mode|Target|Packed adds|Gathers|Scalar mul|Stack-address lines|',
            '|---|---|---:|---:|---:|---:|']
    for t in TARGETS:
        for f in ('direct','graph','slp','none','late','clean'):
            c=result[(33,31,256),3,t,f+':checked']['counts']
            lines.append(f"|{f}|{t}|{c['packed_add']}|{c['gathers']}|{c['scalar_mul']}|{c['stack_operands']}|")
    lines+=['', 'Control comparisons on 33×31 O3 (complete ten-round kernel ranges); '
            'C++ has no Axiom safety flag. Ratios are not uncertainty estimates.', '',
            '|Target|Mode|Safety|Median µs (range)|Mode/direct|Mode/C++|',
            '|---|---|---|---:|---:|---:|']
    focus=(33,31,256)
    for t in TARGETS:
        cpp=result[focus,3,t,'cpp']
        def cell(x):
            return f"{x['median']*1e6:.3f} ({min(x['kernels'])*1e6:.3f}–{max(x['kernels'])*1e6:.3f})"
        lines.append(f"|{t}|C++|—|{cell(cpp)}|—|1.000×|")
        for safety in SAFETIES:
            direct=result[focus,3,t,'direct:'+safety]['median']
            for f in FAMILIES:
                x=result[focus,3,t,f+':'+safety]
                lines.append(f"|{t}|{f}|{safety}|{cell(x)}|"
                             f"{x['median']/direct:.3f}×|{x['median']/cpp['median']:.3f}×|")
    lines+=['','Static emitted text is not a dynamic instruction count. All explicit AVX2 '
            'assemblies passed a textual zmm/mask-register guard, not a complete ISA decoder. '
            'All 16 accepted/current direct artifact triples matched within their cohorts. '
            'No new comparable workload identity is claimed. '
            '[Raw samples and code observations](verification/matvec-target-controls). '
            'The direct path remains the default; repeat the fixed-target protocol on the '
            'earlier host before seeking a portable rule.']
    return lines


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('raw_folder', type=Path)
    print(f'PASS {len(audit_raw(parser.parse_args().raw_folder))} configurations, complete raw rounds, emitted artifacts and independent oracles')
