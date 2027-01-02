"""Validate ordered matvec schedule samples and summarize measured costs."""
import json
from pathlib import Path
from statistics import median

from boundary_bench import ACCEPTED, THREADS, digest, parse_output
from matvec_schedule import (FAMILIES, LEVELS, MODES, ROUNDS, SAFETIES, SHAPES,
                             SOURCES, counts, expected, flags, order, source, timed_region)
from saxpy_store_evidence import sha


def need(ok, detail):
    if not ok:
        raise ValueError('matvec schedule: ' + detail)


def key(row):
    return tuple(row['shape']), row['level']


def filename(shape, level):
    return '-'.join(map(str, shape)) + f'-O{level}.json'


def load(path):
    data = json.loads(path.read_bytes())
    need([key(c) for c in data['cases']] ==
         [(shape, level) for shape in SHAPES for level in LEVELS], 'chunk inventory')
    rows = []
    for chunk in data['cases']:
        name = filename(*key(chunk))
        need(chunk['name'] == name, 'chunk path')
        raw = (path.with_suffix('') / name).read_bytes()
        need(digest(raw) == chunk['sha256'], 'chunk digest')
        cohort = json.loads(raw)
        need(all(key(c) == key(chunk) for c in cohort), 'chunk key')
        rows.extend(cohort)
    return {**data, 'rows': rows}


def validate(data, root=Path('.')):
    need(data.get('schema') == 1 and data.get('accepted') == ACCEPTED
         and data.get('rounds') == ROUNDS and data.get('warmups') == 1
         and sha(data.get('compiler_revision'), 40)
         and sha(data.get('runner_base_revision'), 40), 'protocol')
    # Source-identical follow-up to the published cleanup controls.
    breadth = json.loads((root/'metrics/verification/late-cleanup-breadth.json').read_bytes())
    for field in ('compiler_sha256', 'reference_sha256', 'runtime_sha256',
                  'reference_runtime_sha256'):
        need(sha(data.get(field)) and data[field] == breadth[field], 'compiler provenance')
    need(data['sources'] == {p:digest((root/p).read_bytes()) for p in SOURCES},
         'source hashes')
    host = data['host']
    need(type(host.get('core')) is int and host['core'] in host.get('allowed_cpus', [])
         and host.get('cpu') and host.get('threads') == THREADS
         and str(host.get('llvm', '')).startswith('18.'), 'host')
    plan = [(shape, level, mode) for shape in SHAPES for level in LEVELS for mode in MODES]
    need([(*key(c), c['mode']) for c in data['rows']] == plan, 'mode inventory')
    positions = {(r, *k):i for r in range(-1, ROUNDS) for i,k in enumerate(order(r))}
    result = {}
    for row in data['rows']:
        shape, level = key(row)
        mode = row['mode']
        oracle = expected(*shape)
        need(row['source_sha256'] == digest(source(*shape).encode())
             and row['expected_sha256'] == digest(oracle), 'source or oracle')
        need(row['flags'] == flags(shape, level, mode)
             and all(sha(row[h]) for h in ('llvm_sha256', 'asm_sha256')), 'flags or code digest')
        if mode == 'cpp':
            need(row['remarks'] == row['timed_assembly'] == ''
                 and row['timed_counts'] is None and row['remarks_llvm_sha256'] is None,
                 'C++ observation fields')
        else:
            need(row['remarks_llvm_sha256'] == row['llvm_sha256']
                 and isinstance(row['remarks'], str)
                 and row['timed_assembly'] and row['timed_counts'] == counts(row['timed_assembly']),
                 'remarks or timed assembly')
        hashes, sizes = set(), set()
        kernels, builds = [], []
        for phase in ('build', 'samples'):
            obs = row[phase]
            need([(o['round'],o['position']) for o in obs] ==
                 [(r,positions[r,shape,level,mode]) for r in range(-1,ROUNDS)],
                 'sample inventory/order')
            for o in obs:
                need(type(o['returncode']) is int and o['returncode'] == 0
                     and o['stderr'] == '' and type(o['wall_ns']) is int and o['wall_ns'] > 0,
                     'process result')
                if phase == 'build':
                    need(o['stdout'] == '' and sha(o['binary_sha256'])
                         and type(o['bytes']) is int and o['bytes'] > 0, 'build result')
                    hashes.add(o['binary_sha256'])
                    sizes.add(o['bytes'])
                    if o['round'] >= 0:
                        builds.append(o['wall_ns'])
                else:
                    try:
                        elapsed = parse_output(o['stdout'].encode('ascii'), oracle)
                    except (ValueError, UnicodeError, AttributeError) as exc:
                        raise ValueError('matvec schedule: full numerical output/time') from exc
                    need(elapsed == o['kernel_seconds'], 'kernel time')
                    if o['round'] >= 0:
                        kernels.append(float(elapsed))
        need(len(hashes) == len(sizes) == 1, 'repeat binary')
        result[shape,level,mode] = dict(kernel=median(kernels), compile_ns=median(builds),
                                       kernels=kernels, builds=builds, binary=next(iter(hashes)),
                                       size=next(iter(sizes)), counts=row['timed_counts'])
    for shape in SHAPES:
        for level in LEVELS:
            for safety in SAFETIES:
                accepted = result[shape,level,'accepted:'+safety]
                direct = result[shape,level,'direct:'+safety]
                need(accepted['binary'] == direct['binary'], 'accepted/direct baseline')
    return result


def audit_raw(folder):
    """Cross-check complete cohorts against raw emission and round checkpoints."""
    manifest = json.loads((folder/'manifest.json').read_bytes())
    need([key(c) for c in manifest['cases']] ==
         [(shape,level) for shape in SHAPES for level in LEVELS], 'raw chunk inventory')
    rows = []
    for chunk in manifest['cases']:
        need(chunk['name']==filename(*key(chunk)), 'raw chunk path')
        data = (folder/chunk['name']).read_bytes()
        need(digest(data) == chunk['sha256'], 'raw chunk digest')
        rows.extend(json.loads(data))
    for row in rows:
        ident = filename(*key(row)).removesuffix('.json')+'-'+row['mode'].replace(':','-')
        artifacts = folder/'artifacts'
        ir = (artifacts/(ident+'.ll')).read_bytes()
        asm = (artifacts/(ident+'.s')).read_bytes()
        remarks = (artifacts/(ident+'.remarks')).read_text()
        need(digest(ir) == row['llvm_sha256'] and digest(asm) == row['asm_sha256']
             and remarks == row['remarks'], 'raw emitted artifact')
        if row['mode'] != 'cpp':
            need(timed_region(asm.decode()) == row['timed_assembly'], 'raw timed region')
    for phase in ('build','samples'):
        for r in range(-1,ROUNDS):
            raw = json.loads((folder/f'{phase}-{r}.json').read_bytes())
            want = [dict(shape=row['shape'],level=row['level'],mode=row['mode'],
                         observation=row[phase][r+1]) for row in rows]
            need(raw == want, 'raw checkpoint mismatch')
    return validate({**manifest,'rows':rows},Path(__file__).resolve().parents[1])



def report(data, root=Path('.')):
    r = validate(data, root)
    lines = ['', '## Rectangular matvec schedule and compilation cost', '',
             'Matched controls reuse three existing rectangular shapes at O2/O3, with checked and unchecked paths. '
             'The independent oracle checks every output. Each configuration has one warmup and ten interleaved '
             'full compile/link observations, followed by a separate interleaved native execution phase. '
             'Build wall time includes the driver/linker and process launch; kernel time uses the program clock. '
             'No new comparable workload identity is claimed.', '',
             '|Shape|Level|Safety|Graph/direct kernel|SLP/direct|None/direct|Late/direct|Cleanup/direct|Cleanup/late|Cleanup/direct build|',
             '|---|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for shape in SHAPES:
        for l in LEVELS:
            for safety in SAFETIES:
                x = {f:r[shape,l,f+':'+safety] for f in FAMILIES}
                direct = x['direct']
                ratios = [x[f]['kernel']/direct['kernel'] for f in ('graph','slp','none','late','clean')]
                ratios += [x['clean']['kernel']/x['late']['kernel'],
                           x['clean']['compile_ns']/direct['compile_ns']]
                lines.append(f'|{shape[0]}×{shape[1]}|O{l}|{safety}|'+
                             '|'.join(f'{v:.3f}×' for v in ratios)+'|')
    kernel_ratios = []
    build_ratios = []
    cpp_ratios = []
    for shape in SHAPES:
        for l in LEVELS:
            for safety in SAFETIES:
                direct = r[shape,l,'direct:'+safety]
                clean = r[shape,l,'clean:'+safety]
                kernel_ratios.append(clean['kernel']/direct['kernel'])
                build_ratios.append(clean['compile_ns']/direct['compile_ns'])
                cpp_ratios.append(clean['kernel']/r[shape,l,'cpp']['kernel'])
    lines += ['', f"Cleanup/direct median kernel ratios span {min(kernel_ratios):.3f}–"
              f"{max(kernel_ratios):.3f}× ({sum(x>1 for x in kernel_ratios)}/{len(kernel_ratios)} "
              f"rows slower); compile/link wall-time ratios span {min(build_ratios):.3f}–"
              f"{max(build_ratios):.3f}× ({sum(x>1 for x in build_ratios)}/{len(build_ratios)} "
              f"rows slower). Cleanup/C++ kernel ratios span {min(cpp_ratios):.3f}–"
              f"{max(cpp_ratios):.3f}×. All twelve accepted/current direct build hashes match "
              "within the current study. These are sample medians, not portable performance claims."]
    lines += ['', 'Absolute observations for the 33×31 O3 case (median, with the range '
              'across all ten measured kernel rounds). C++ has no Axiom bounds-check flag.', '',
              '|Mode|Safety|Kernel µs median (range)|Compile/link ms median|',
              '|---|---|---:|---:|']
    cpp = r[(33,31,256),3,'cpp']
    def absolute(x):
        samples = x['kernels']
        return (f"{x['kernel']*1e6:.3f} ({min(samples)*1e6:.3f}–{max(samples)*1e6:.3f})"
                f"|{x['compile_ns']/1e6:.3f}|")
    lines.append('|C++|—|'+absolute(cpp))
    for safety in SAFETIES:
        for family in FAMILIES:
            lines.append(f'|{family}|{safety}|'+absolute(r[(33,31,256),3,family+':'+safety]))
    lines += ['', 'The following static counts are from emitted assembly between clock calls on '
              'the previously adverse 33×31 O3 workload. They count textual occurrences, not executed instructions; '
              'a call may move work outside the region. Stack-address syntax counts lines using rsp/rbp addressing, not load/store traffic. No causal or portable timing claim is made.', '',
              '|Mode|Safety|Scalar add/mul|Packed add/mul|Gather|Stack-address syntax|Fused|Calls|Binary bytes|',
              '|---|---|---:|---:|---:|---:|---:|---|---:|']
    for safety in SAFETIES:
        for family in ('direct','graph','slp','none','late','clean'):
            x = r[(33,31,256),3,family+':'+safety]
            c = x['counts']
            lines.append(f"|{family}|{safety}|{c['scalar_add']}/{c['scalar_mul']}|"
                         f"{c['packed_add']}/{c['packed_mul']}|{c['gathers']}|{c['stack_operands']}|{c['fused']}|"
                         f"{', '.join(c['calls']) or 'none'}|{x['size']}|")
    # This is a cross-session observation, not a controlled CPU experiment.
    # Retain the adverse old result and validate its exact source/flag binding.
    from late_cleanup_breadth_evidence import load as old_load, validate as old_validate
    old = old_load(root/'metrics/verification/late-cleanup-breadth.json')
    older = old_validate(old, root)
    focus = (33,31,256)
    prior = next(c for c in old['cases'] if c['family']=='matvec' and tuple(c['args'])==focus)
    current = {c['mode']:c for c in data['rows'] if key(c)==(focus,3)}
    need(all(c['source_sha256']==prior['source_sha256'] for c in current.values()),
         'historical source comparison')
    matched = 0
    same_bin = 0
    same_asm = 0
    for m in ('cpp',*(f'{f}:{s}' for s in SAFETIES for f in ('accepted','direct','late','clean'))):
        p = next(c for c in prior['modes'] if c['level']==3 and c['mode']==m)
        c = current[m]
        need(p['flags']==c['flags'], 'historical flags')
        matched += 1
        same_bin += p['binary_sha256']==c['build'][0]['binary_sha256']
        same_asm += p['asm_sha256']==c['asm_sha256']
    lines += ['', '### Cross-session reversal on the previously adverse shape', '',
              f"The earlier breadth run observed **{old['host']['cpu']}**; this run observed "
              f"**{data['host']['cpu']}**. Both use a core pin and the same compiler/runtime binary "
              'fingerprints and source/flags on this shape, but the CPU models, exposed feature sets and '
              f'native artifacts differ ({same_bin}/{matched} binary hashes and {same_asm}/{matched} '
              'assembly hashes match across these selected modes). Native target selection, '
              'file-name-dependent artifacts and shared-host timing variation prevent a controlled causal '
              'comparison. This is not a fixed-ISA or same-host reproduction.', '',
              '|Observation|Safety|Direct median µs|Cleanup median µs|Cleanup/direct|Cleanup/late|',
              '|---|---|---:|---:|---:|---:|']
    for safety in SAFETIES:
        previous = older['matvec',focus,3,safety]['medians']
        for label,x in (('Previous breadth',previous),
                        ('Current matched',{m:r[focus,3,m]['kernel'] for m in current})):
            direct,clean,late=(x[f+':'+safety] for f in ('direct','clean','late'))
            lines.append(f'|{label}|{safety}|{direct*1e6:.3f}|{clean*1e6:.3f}|'
                         f'{clean/direct:.3f}×|{clean/late:.3f}×|')
    prev_features=set(old['host']['processor_flags'])
    curr_features=set(data['host']['processor_flags'])
    lines += ['', 'Exposed CPU feature differences: prior only '
              + (', '.join(sorted(prev_features-curr_features)) or 'none')
              + '; current only ' + (', '.join(sorted(curr_features-prev_features)) or 'none') + '.']
    lines += ['', 'Retain both observations, including the earlier adverse ratio; '
              'the relative schedule result is not portable. The remaining prerequisite is a fixed-target '
              'comparison, ideally repeated on both CPU models before attributing the reversal to a '
              'specific architecture or changing defaults.']
    lines += ['', 'Ratios above use medians; individual samples, exact output and static text are retained '
              'in [raw chunks](verification/matvec-schedule). '
              'The [protocol](../bench/README.md#rectangular-matvec-schedule-controls) describes the '
              'compiler and host binding. The direct path remains the default.']
    return lines

if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('raw_folder', type=Path)
    args = parser.parse_args()
    print(f'PASS {len(audit_raw(args.raw_folder))} configurations, complete raw rounds, emission and independent oracles')
