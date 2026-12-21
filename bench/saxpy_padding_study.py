#!/usr/bin/env python3
"""Isolate storage extent from active loop extent for one existing SAXPY case."""
import argparse
from datetime import datetime, timezone
import gzip
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

from boundary_bench import ACCEPTED, THREADS, digest, parse_output, revision
from matvec_bench import machine

ROOT = Path(__file__).resolve().parents[1]
CASES = (('compact', 31, 31), ('storage', 32, 31), ('active', 32, 32))
VARIANTS = ('constant', 'runtime')
REPEATS = 2048  # Existing length-31 workload; no new logical benchmark case.
ROUNDS = 10
CPP = 'bench/cpp/saxpy_padding_control.cpp'
SOURCES = ('bench/saxpy_padding_study.py', CPP, 'bench/boundary_bench.py', 'bench/matvec_bench.py')
COMMON = ['-O3', '-march=native']
GRAPH = [*COMMON, '--unchecked', '--via-ir', '--ir-cprop', '--ir-dse']
MODES = {
    'cpp': ['-std=c++20', *COMMON, '-ffp-contract=off'],
    'direct': [*COMMON, '--unchecked'],
    'graph': GRAPH,
    'slp': [*GRAPH, '--ir-slp'],
}


def extent(label):
    return next((storage, active) for key, storage, active in CASES if key == label)


def source(label, variant):
    storage, active = extent(label)
    if variant not in VARIANTS:
        raise ValueError('unknown variant')
    bias = '    let bias = 0;'
    if variant == 'runtime':
        bias = '    let mut bias = 0;\n    if clock() < 0.0 { bias = 1; }'
    pad = ''
    guard = '12345.0'
    if storage == 32:
        pad = '    a[31] = bias as f64;\n    b[31] = 12345.0;\n'
        guard = 'b[31]'
    return f'''fn kernel(a: [f64; {storage}], b: mut [f64; {storage}]) {{
    for i in 0..{active} {{ b[i] = 3.0*a[i] + b[i]; }}
}}
fn main() -> i64 {{
    let mut a: [f64; {storage}];
    let mut b: [f64; {storage}];
{bias}
    for i in 0..31 {{
        a[i] = (i%7-3+bias) as f64;
        b[i] = (i%5-2) as f64;
    }}
{pad}    let start = clock();
    for rep in 0..{REPEATS} {{ kernel(a,b); }}
    let elapsed = clock()-start;
    print(elapsed);
    for i in 0..31 {{ print(b[i]); }}
    print({guard});
    print(bias);
    return 0;
}}
'''


def expected():
    # Exact integer values expressed as f64; the padding guard must be
    # unchanged and an unexpected opaque bias must fail the full oracle.
    return (''.join(f'{i%5-2+REPEATS*3*(i%7-3)}\n' for i in range(31))
            + '12345\n0\n').encode()


def plan(round_id):
    # Interleave arms/routes within each round; rotate and reverse the order
    # rather than timing all runs of one arm consecutively.
    rows = [(v, label, mode) for v in VARIANTS for label, _, _ in CASES for mode in MODES]
    off = ((round_id + 1) * 5) % len(rows)
    rows = rows[off:] + rows[:off]
    return rows if round_id % 2 == 0 else list(reversed(rows))


def flags(label, variant, mode):
    out = list(MODES[mode])
    if mode == 'cpp':
        storage, active = extent(label)
        out += [f'-DSTORAGE={storage}', f'-DACTIVE={active}', f'-DREPEATS={REPEATS}']
        if variant == 'runtime':
            out += ['-DAXIOM_OPAQUE_INPUT']
    return out


def static_counts(ir, asm):
    return dict(scalar_fadd=len(re.findall(r'\bfadd double ', ir)),
                vector_widths=[int(n) for n in re.findall(r'\bfadd <(\d+) x double>', ir)],
                scalar_add=len(re.findall(r'\b(?:v?addsd)\b', asm)),
                packed_add=len(re.findall(r'\b(?:v?addpd)\b', asm)))


def run(cmd):
    return subprocess.run(cmd, capture_output=True, check=True, timeout=90)


def observe(binary, core):
    start = time.perf_counter_ns()
    result = subprocess.run(['taskset', '-c', str(core), str(binary)],
                            env=dict(os.environ, **THREADS), capture_output=True, timeout=90)
    wall = time.perf_counter_ns() - start
    if result.returncode or result.stderr:
        raise ValueError('failed SAXPY control execution')
    elapsed = parse_output(result.stdout, expected())
    return dict(returncode=result.returncode, stdout=result.stdout.decode('ascii'),
                stderr=result.stderr.decode('ascii'), kernel_seconds=elapsed, wall_ns=wall)


def record(compiler, reference, core, output):
    partial = output.with_suffix('.partial.json.gz')
    if output.exists() or partial.exists() or core not in os.sched_getaffinity(0):
        raise ValueError('existing output or unavailable CPU')
    if revision(reference.parents[2]) != ACCEPTED:
        raise ValueError('reference is not the accepted compiler')
    data = dict(schema=1, utc=datetime.now(timezone.utc).isoformat(),
                revision=revision(ROOT), compiler_revision=revision(compiler.parents[2]),
                accepted=ACCEPTED, compiler_sha256=digest(compiler.read_bytes()),
                reference_sha256=digest(reference.read_bytes()),
                runtime_sha256=digest((compiler.parent/'libaxiom_rt.a').read_bytes()),
                sources={p:digest((ROOT/p).read_bytes()) for p in SOURCES},
                host=machine(core), repeats=REPEATS, rounds=ROUNDS, warmups=1,
                cases=[], observations=[])
    with tempfile.TemporaryDirectory(prefix='axiom-padding-study-') as tmp:
        folder=Path(tmp)
        binaries={}
        for v in VARIANTS:
            for label, _, _ in CASES:
                x=folder/f'{v}-{label}.ax'
                x.write_text(source(label,v))
                ref=folder/'accepted'
                run([reference,x,*MODES['direct'],'-o',ref])
                row=dict(variant=v,label=label,source_sha256=digest(x.read_bytes()),
                         reference_sha256=digest(ref.read_bytes()),reference=observe(ref,core),modes=[])
                for mode in MODES:
                    binary=folder/f'{v}-{label}-{mode}'
                    opts=flags(label,v,mode)
                    if mode=='cpp':
                        base=['clang++-18',*opts,ROOT/CPP]
                        ir=run([*base,'-S','-emit-llvm','-o','-'])
                        asm=run([*base,'-S','-o','-'])
                        remarks=''
                    else:
                        base=[compiler,x,*opts]
                        ir=run([*base,'--remarks','--emit-llvm'])
                        asm=run([*base,'--emit-asm'])
                        remarks=ir.stderr.decode()
                        assert ir.stdout==run([*base,'--emit-llvm']).stdout
                    run([*base,'-o',binary])
                    ir_text,asm_text=ir.stdout.decode(),asm.stdout.decode()
                    row['modes'].append(dict(mode=mode,flags=opts,binary_sha256=digest(binary.read_bytes()),
                        llvm=ir_text,llvm_sha256=digest(ir.stdout),asm=asm_text,asm_sha256=digest(asm.stdout),
                        remarks=remarks,remarks_sha256=digest(remarks.encode()),counts=static_counts(ir_text,asm_text)))
                    binaries[(v,label,mode)]=binary
                data['cases'].append(row)
        for round_id in range(-1,ROUNDS):
            for position,(v,label,mode) in enumerate(plan(round_id)):
                sample=observe(binaries[v,label,mode],core)
                data['observations'].append(dict(round=round_id,position=position,variant=v,label=label,mode=mode,**sample))
            print(f'PASS round {round_id}: full output and sentinel in all {len(binaries)} configurations',flush=True)
            partial.write_bytes(gzip.compress((json.dumps(data,separators=(',',':'))+'\n').encode(),mtime=0))
    output.write_bytes(partial.read_bytes())
    partial.unlink()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compiler',type=Path,required=True)
    p.add_argument('--reference',type=Path,required=True)
    p.add_argument('--core',type=int,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    record(a.compiler.resolve(),a.reference.resolve(),a.core,a.output.resolve())
