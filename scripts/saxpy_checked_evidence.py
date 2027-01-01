"""Audit short-width checked/unchecked composition measurements."""
from pathlib import Path
import re
from statistics import median

from boundary_bench import ACCEPTED, digest, parse_output
from saxpy_checked_composition import (CASES, CHECKED, FAMILIES, MODES, REPEATS,
    ROUNDS, SOURCES, cpp_program, flags, order, program, trap_expected, trap_program)
from saxpy_padding_study import static_counts
from saxpy_runtime_control import expected
from saxpy_store_evidence import body, sha


def need(condition, detail):
    if not condition:
        raise ValueError('checked SAXPY composition: '+detail)


def validate(data, root=Path('.')):
    need(data.get('schema') == 1 and data.get('accepted') == ACCEPTED
         and data.get('repeats') == REPEATS and data.get('rounds') == ROUNDS
         and data.get('warmups') == 1 and sha(data.get('revision'),40)
         and sha(data.get('compiler_revision'),40), 'protocol')
    need(all(sha(data.get(k)) for k in ('compiler_sha256','reference_sha256',
         'runtime_sha256','reference_runtime_sha256')), 'compiler/runtime hashes')
    need(data.get('sources') == {p:digest((root/p).read_bytes()) for p in SOURCES}, 'source hashes')
    host = data['host']
    need(type(host.get('core')) is int and host['core'] in host.get('allowed_cpus',[])
         and isinstance(host.get('cpu'),str) and bool(host['cpu'])
         and str(host.get('llvm','')).startswith('18.')
         and isinstance(host.get('clang'),str) and bool(host['clang']), 'host')
    cases = data['cases']
    need([(c['n'],c['repeated'],c['level']) for c in cases] == list(CASES)
         and all(type(c['repeated']) is bool for c in cases), 'case inventory')
    hashes, shapes, assembly = {}, {}, {}
    for c, key in zip(cases, CASES):
        n, repeated, level = key
        need(c['source_sha256'] == digest(program(n,repeated).encode())
             and c['cpp_source_sha256'] == digest(cpp_program(root,n,repeated).encode())
             and c['trap_source_sha256'] == digest(trap_program(n,repeated).encode()), 'program hashes')
        need([m['mode'] for m in c['modes']] == list(MODES), 'mode inventory')
        for m in c['modes']:
            mode = m['mode']
            need(m['flags'] == flags(n,level,mode) and sha(m['binary_sha256']), 'mode flags/binary')
            counts = static_counts(body(m,'llvm'),body(m,'asm'))
            need(m['counts'] == counts, 'code shape')
            hashes[*key,mode] = m['binary_sha256']
            shapes[*key,mode] = counts
            assembly[*key,mode] = m['asm']['sha256']
        need([m['mode'] for m in c['traps']] == list(CHECKED), 'checked trap inventory')
        for m in c['traps']:
            need(sha(m['binary_sha256']) and type(m['returncode']) is int
                 and {k:m[k] for k in ('returncode','stdout','stderr')} == trap_expected(n),
                 'checked trap outcome')
    planned = [(r,i,*k) for r in range(-1,ROUNDS) for i,k in enumerate(order(r))]
    rows = data['observations']
    need([(r['round'],r['position'],r['n'],r['repeated'],r['level'],r['mode']) for r in rows] == planned
         and all(type(r['repeated']) is bool for r in rows), 'sample inventory/order')
    samples = {(*c,m):[] for c in CASES for m in MODES}
    walls = {k:[] for k in samples}
    for row,(r,_,n,repeated,level,mode) in zip(rows,planned):
        need(type(row['returncode']) is int and row['returncode'] == 0 and row['stderr'] == ''
             and type(row['wall_ns']) is int and row['wall_ns'] > 0, 'native process')
        try:
            elapsed = parse_output(row['stdout'].encode('ascii'),expected(n,REPEATS))
        except (KeyError,AttributeError,UnicodeError,ValueError) as error:
            raise ValueError('checked SAXPY composition: full output and valid elapsed time') from error
        need(row['kernel_seconds'] == elapsed, 'kernel time mismatch')
        if r >= 0:
            samples[n,repeated,level,mode].append(float(elapsed))
            walls[n,repeated,level,mode].append(row['wall_ns'])
    summary = {}
    for key in CASES:
        for safety in ('checked','unchecked'):
            kinds = {family:f'{family}-{safety}' for family in FAMILIES}
            names = ('cpp',*kinds.values())
            timing = {mode:samples[*key,mode] for mode in names}
            ratios = [b/a for a,b in zip(timing[kinds['composed']],timing[kinds['rse']])]
            summary[*key,safety] = dict(
                median={mode:median(timing[mode]) for mode in names},
                ranges={mode:(min(timing[mode]),max(timing[mode])) for mode in names},
                process_median_ns={mode:median(walls[*key,mode]) for mode in names},
                rse_composed_ratio=median(ratios),
                rse_composed_range=(min(ratios),max(ratios)),
                same_binary=hashes[*key,kinds['composed']]==hashes[*key,kinds['rse']],
                same_reference_binary=hashes[*key,kinds['accepted']]==hashes[*key,kinds['direct']],
                same_reference_asm=assembly[*key,kinds['accepted']]==assembly[*key,kinds['direct']],
                shapes={mode:shapes[*key,mode] for mode in names})
    return summary


def focus_loop(data):
    """Count instructions in the observed natural width-32 checked O2 backedge.

    The specific archived AVX-512 main has one self-targeted conditional
    branch. Do not generalize this textual analysis to arbitrary CFGs.
    """
    case=next(c for c in data['cases'] if (c['n'],c['repeated'],c['level'])==(32,False,2))
    result={}
    for m in case['modes']:
        if m['mode'] not in ('direct-checked','graph-checked','composed-checked','rse-checked'):
            continue
        asm=body(m,'asm')
        labels=list(re.finditer(r'(?m)^([.]LBB[0-9_]+):$',asm))
        need(len(labels)==1,'focus loop label')
        label=labels[0]
        back=list(re.finditer(r'(?m)^\s*jne\s+'+re.escape(label.group(1))+r'\s*$',asm))
        need(len(back)==1 and label.end()<back[0].start(),'focus loop backedge')
        loop=asm[label.end():back[0].start()]
        need(len(re.findall(r'(?m)^\s*addq\s+\$-16,',loop))==1,'focus loop repeat stride')
        result[m['mode']]=dict(packed_multiply=len(re.findall(r'\bvmulpd\b',loop)),
            packed_add=len(re.findall(r'\bvaddpd\b',loop)),
            stack_operand_instructions=sum('(%rsp)' in line for line in loop.splitlines()),
            packed_stack_stores=len(re.findall(r'(?m)^\s*vmovupd\s+%zmm[0-9]+,\s*(?:-?[0-9]+)?\(%rsp\)',loop)))
    return result
