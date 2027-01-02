#!/usr/bin/env python3
"""Matched compile-cost and ordered matvec schedule controls on existing shapes."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from boundary_bench import ACCEPTED, THREADS, digest, parse_output, revision
from matvec_bench import CPP, source, expected
from saxpy_checked_composition import machine

ROOT = Path(__file__).resolve().parents[1]
SHAPES = ((31, 33, 256), (33, 31, 256), (64, 129, 32))
LEVELS = (2, 3)
SAFETIES = ('checked', 'unchecked')
FAMILIES = ('accepted', 'direct', 'graph', 'slp', 'none', 'late', 'clean')
MODES = ('cpp',) + tuple(f'{f}:{s}' for s in SAFETIES for f in FAMILIES)
ROUNDS = 10
SOURCES = ('bench/matvec_schedule.py', 'bench/matvec_bench.py',
           'bench/boundary_bench.py', 'bench/saxpy_checked_composition.py', CPP)


def flags(shape, level, mode):
    rows, cols, repeats = shape
    opts = [f'-O{level}', '-march=native']
    if mode == 'cpp':
        return ['-std=c++20', *opts, '-ffp-contract=off', f'-DROWS={rows}',
                f'-DCOLS={cols}', f'-DREPEATS={repeats}']
    family, safety = mode.split(':')
    if family not in FAMILIES or safety not in SAFETIES:
        raise ValueError(mode)
    if safety == 'unchecked':
        opts.append('--unchecked')
    if family not in ('accepted', 'direct'):
        opts.extend(('--via-ir', '--ir-cprop', '--ir-dse'))
    if family in ('slp', 'none', 'late', 'clean'):
        opts.append('--ir-slp')
    if family in ('none', 'late', 'clean'):
        opts.append('--ir-unroll=' + ('late-clean' if family == 'clean' else family))
    return opts


def order(round_id):
    cases = [(shape, level) for shape in SHAPES for level in LEVELS]
    offset = (round_id + 1) % len(cases)
    cases = cases[offset:] + cases[:offset]
    if round_id % 2:
        cases.reverse()
    for i, (shape, level) in enumerate(cases):
        offset = (round_id + 1 + i*3) % len(MODES)
        modes = MODES[offset:] + MODES[:offset]
        if round_id % 2:
            modes = tuple(reversed(modes))
        for mode in modes:
            yield shape, level, mode


def timed_region(asm):
    """Static emitted text between the two clock calls; not dynamic counters."""
    lines = asm.splitlines()
    clocks = [i for i, line in enumerate(lines)
              if re.match(r'^\s*callq\s+ax_clock@PLT\s*$', line)]
    if len(clocks) != 2:
        raise ValueError('expected two clock calls in emitted assembly')
    return '\n'.join(lines[clocks[0]+1:clocks[1]]) + '\n'


def counts(region):
    return dict(packed_add=len(re.findall(r'\bv?addpd\b', region)),
                packed_mul=len(re.findall(r'\bv?mulpd\b', region)),
                scalar_add=len(re.findall(r'\bv?addsd\b', region)),
                scalar_mul=len(re.findall(r'\bv?mulsd\b', region)),
                fused=len(re.findall(r'\bv(?:f|fn)m(?:add|sub)\d+[ps][ds]\b',region)),
                gathers=len(re.findall(r'\bvgather[dpq]+\b', region)),
                calls=re.findall(r'^\s*callq?\s+([^\s#]+)', region, re.M),
                stack_operands=sum(bool(re.search(r'\([^)]*%(?:rsp|rbp)[^)]*\)', line))
                                   for line in region.splitlines()))


def record(compiler, reference, core, output):
    latest = revision(compiler.parents[2])
    if revision(reference.parents[2]) != ACCEPTED or core not in os.sched_getaffinity(0):
        raise ValueError('reference or pin')
    for checkout in (compiler.parents[2], reference.parents[2]):
        subprocess.run(['git', '-C', checkout, 'diff', '--exit-code', 'HEAD', '--',
                        'src', 'include', 'runtime', 'CMakeLists.txt', 'CMakePresets.json'],
                       check=True, capture_output=True)
    output.mkdir()  # Do not overwrite earlier work, even if interrupted.
    artifacts = output/'artifacts'
    artifacts.mkdir()
    manifest = dict(schema=1, runner_base_revision=revision(ROOT), utc=datetime.now(timezone.utc).isoformat(),
                    compiler_revision=latest, accepted=ACCEPTED, host=machine(core),
                    compiler_sha256=digest(compiler.read_bytes()),
                    reference_sha256=digest(reference.read_bytes()),
                    runtime_sha256=digest((compiler.parent/'libaxiom_rt.a').read_bytes()),
                    reference_runtime_sha256=digest((reference.parent/'libaxiom_rt.a').read_bytes()),
                    sources={p:digest((ROOT/p).read_bytes()) for p in SOURCES},
                    rounds=ROUNDS, warmups=1, cases=[])
    env = dict(os.environ, **THREADS)
    rows = {}

    def invoke(cmd):
        start = perf_counter_ns()
        p = subprocess.run(['taskset','-c',str(core),*map(str,cmd)], env=env,
                           capture_output=True, timeout=120)
        elapsed = perf_counter_ns()-start
        if p.returncode:
            raise RuntimeError((cmd, p.returncode, p.stderr.decode(errors='replace')))
        return p, elapsed

    def clean(cmd):
        p, elapsed = invoke(cmd)
        if p.stdout or p.stderr:
            raise ValueError(('unexpected build output', cmd, p.stdout, p.stderr))
        return dict(wall_ns=elapsed, returncode=p.returncode, stdout=p.stdout.decode(), stderr=p.stderr.decode())

    with TemporaryDirectory(prefix='axiom-matvec-schedule-') as tmp:
        folder = Path(tmp)
        oracles, commands, finals = {}, {}, {}
        for shape in SHAPES:
            shape_name = '-'.join(map(str, shape))
            src = folder/f'matvec-{shape_name}.ax'
            src.write_text(source(*shape))
            oracles[shape] = expected(*shape)
            for level in LEVELS:
                for mode in MODES:
                    key = shape, level, mode
                    ident = f'{shape_name}-O{level}-{mode.replace(":", "-")}'
                    opts = flags(*key)
                    if mode == 'cpp':
                        cmd = ['clang++-18', *opts, ROOT/CPP]
                        ir, _ = invoke([*cmd,'-S','-emit-llvm','-o','-'])
                        asm, _ = invoke([*cmd,'-S','-o','-'])
                        remarks = ''
                        region = ''
                        remarks_llvm_sha256 = None
                    else:
                        tool = reference if mode.startswith('accepted:') else compiler
                        cmd = [tool, src, *opts]
                        ir, _ = invoke([*cmd,'--emit-llvm'])
                        asm, _ = invoke([*cmd,'--emit-asm'])
                        with_remarks, _ = invoke([*cmd,'--emit-llvm','--remarks'])
                        if ir.stdout != with_remarks.stdout:
                            raise ValueError('remarks changed LLVM')
                        remarks = with_remarks.stderr.decode()
                        remarks_llvm_sha256 = digest(with_remarks.stdout)
                        region = timed_region(asm.stdout.decode())
                    if ir.stderr or asm.stderr:
                        raise ValueError('unexpected code emission diagnostic')
                    (artifacts/f'{ident}.ll').write_bytes(ir.stdout)
                    (artifacts/f'{ident}.s').write_bytes(asm.stdout)
                    (artifacts/f'{ident}.remarks').write_text(remarks)
                    commands[key] = cmd
                    rows[key] = dict(shape=shape, level=level, mode=mode, flags=opts,
                                     source_sha256=digest(src.read_bytes()),
                                     expected_sha256=digest(oracles[shape]),
                                     llvm_sha256=digest(ir.stdout), asm_sha256=digest(asm.stdout),
                                     remarks=remarks, remarks_llvm_sha256=remarks_llvm_sha256,
                                     timed_assembly=region, timed_counts=counts(region) if region else None,
                                     build=[], samples=[])
        # Persist raw evidence after each complete round, even if interrupted.
        def checkpoint(phase, r):
            path = output/f'{phase}-{r}.json'
            path.write_text(json.dumps([dict(shape=key[0],level=key[1],mode=key[2],
                observation=row[phase][-1]) for key,row in rows.items()],separators=(',',':'))+'\n')
        # Independent full compile/link phase: a fresh destination per invocation.
        # Native execution is measured in a separate phase after all builds.
        for r in range(-1, ROUNDS):
            for pos,key in enumerate(order(r)):
                binary = folder/f'output-{r}-{pos}'
                result = clean([*commands[key],'-o',binary])
                data = binary.read_bytes()
                sha = digest(data)
                row = rows[key]
                row['build'].append(dict(round=r, position=pos, **result,
                                         binary_sha256=sha, bytes=len(data)))
                if r == -1:
                    finals[key] = binary
                else:
                    if sha != row['build'][0]['binary_sha256']:
                        raise ValueError('repeat build changed binary')
                    binary.unlink()
            checkpoint('build',r)
            print(f'PASS compile/link round {r}: {len(rows)} configurations', flush=True)
        for r in range(-1, ROUNDS):
            for pos,key in enumerate(order(r)):
                shape, _, _ = key
                p, wall = invoke([finals[key]])
                elapsed = parse_output(p.stdout, oracles[shape])
                if p.stderr:
                    raise ValueError('native stderr')
                row = rows[key]
                row['samples'].append(dict(round=r, position=pos, returncode=p.returncode,
                    stderr=p.stderr.decode(), stdout=p.stdout.decode('ascii'),
                    kernel_seconds=elapsed, wall_ns=wall))
            checkpoint('samples',r)
            print(f'PASS execution round {r}: {len(rows)} full outputs', flush=True)
        for shape in SHAPES:
            for level in LEVELS:
                name='-'.join(map(str,shape))+f'-O{level}.json'
                cohort=[rows[shape,level,mode] for mode in MODES]
                b=(json.dumps(cohort,separators=(',',':'))+'\n').encode()
                (output/name).write_bytes(b)
                manifest['cases'].append(dict(shape=shape,level=level,name=name,sha256=digest(b)))
    (output/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compiler', type=Path, required=True)
    p.add_argument('--reference', type=Path, required=True)
    p.add_argument('--core', type=int, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    record(a.compiler.resolve(), a.reference.resolve(), a.core, a.output.resolve())
