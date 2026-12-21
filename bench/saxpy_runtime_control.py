#!/usr/bin/env python3
"""Isolate sensitivity to an opaque setup value, preserving ordered SAXPY."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from boundary_bench import ACCEPTED, CASES as ORIGINAL, digest, expected as original_expected, revision, sample, source as original_source
from matvec_bench import CAPTURE, ROUNDS, hyperfine_samples, machine

ROOT = Path(__file__).resolve().parents[1]
CASES = tuple((n, repeats) for n, repeats in ORIGINAL if n in (7, 8, 9, 31, 32, 33, 2048))
CPP = 'bench/cpp/saxpy_runtime_control.cpp'
SOURCES = ('bench/saxpy_runtime_control.py', CPP, 'bench/boundary_bench.py', 'bench/matvec_bench.py')
VARIANTS = ('constant', 'runtime')
COMMON = ['-O3', '-march=native']
GRAPH = [*COMMON, '--unchecked', '--via-ir', '--ir-cprop', '--ir-dse']


def modes(variant):
    if variant not in VARIANTS:
        raise ValueError('unknown initialization variant')
    return {
        'cpp': ['-std=c++20', *COMMON, '-ffp-contract=off',
                *(['-DAXIOM_OPAQUE_INPUT'] if variant == 'runtime' else [])],
        'direct-unchecked': [*COMMON, '--unchecked'],
        'graph': GRAPH,
        'slp': [*GRAPH, '--ir-slp'],
        'late': [*GRAPH, '--ir-unroll=late'],
        'slp-late': [*GRAPH, '--ir-slp', '--ir-unroll=late'],
    }


def source(n, repeats, variant):
    if variant not in VARIANTS:
        raise ValueError('unknown initialization variant')
    raw = original_source(n, repeats)
    init = f'    for i in 0..{n} {{\n        a[i]'
    bias = '    let bias = 0;\n'
    if variant == 'runtime':
        bias = '    let mut bias = 0;\n    if clock() < 0.0 { bias = 1; }\n'
    assert raw.count(init) == 1 and raw.count('(i%7-3) as f64') == 1
    return raw.replace(init, bias + init).replace('(i%7-3) as f64', '(i%7-3+bias) as f64').replace(
        '    return 0;\n', '    print(bias);\n    return 0;\n')


def expected(n, repeats):
    # Reject a nonzero runtime flag. On the supported Linux toolchain, both
    # monotonic clocks have nonnegative readings. The flag makes this checked,
    # not an unobserved assumption about actual inputs.
    return original_expected(n, repeats) + b'0\n'


def order(ordinal, variant):
    names = list(modes(variant))
    off = (ordinal * 2 + VARIANTS.index(variant)) % len(names)
    return names[off:] + names[:off]


def variant_order(ordinal):
    return VARIANTS if ordinal % 2 == 0 else tuple(reversed(VARIANTS))


def organize_ir(ir, mode, variant):
    # Count static IR operations in the textual region between two timer calls.
    # This is not a dynamic profile; branches/basic blocks may be laid out
    # non-contiguously, so retain exact source and IR for interpretation.
    clock = r'call\s+(?:noundef\s+)?(?:double|i64)\s+@(?:ax_clock|_ZNSt6chrono3_V212steady_clock3nowEv)\('
    calls = list(re.finditer(clock, ir))
    want = 3 if variant == 'runtime' else 2
    if len(calls) != want:
        raise ValueError(f'{mode} {variant}: expected {want} clock call sites, got {len(calls)}')
    section = ir[calls[-2].end():calls[-1].start()]
    widths = [int(x) for x in re.findall(r'\bfadd <(\d+) x double>', section)]
    return dict(clock_sites=len(calls), scalar_fadd=len(re.findall(r'\bfadd double ', section)),
                vector_fadd=len(widths), vector_fadd_lanes=sum(widths),
                scalar_loads=len(re.findall(r'\bload double ', section)),
                vector_loads=len(re.findall(r'\bload <\d+ x double>', section)),
                vector_stores=len(re.findall(r'\bstore <\d+ x double>', section)))


def record(compiler, reference, core, output):
    if core not in os.sched_getaffinity(0) or revision(reference.parents[2]) != ACCEPTED:
        raise ValueError('unavailable CPU or unverified accepted revision')
    partial = output.with_suffix('.partial.json')
    if output.exists() or partial.exists():
        raise FileExistsError('choose new archive paths')
    common = dict(schema=1, utc=datetime.now(timezone.utc).isoformat(),
                  revision=revision(ROOT), accepted=ACCEPTED, compiler_sha256=digest(compiler.read_bytes()),
                  reference_sha256=digest(reference.read_bytes()), sources={p:digest((ROOT/p).read_bytes()) for p in SOURCES},
                  host=machine(core), capture_source=CAPTURE, capture_sha256=digest(CAPTURE.encode()),
                  rounds=ROUNDS, warmups=1)
    data = dict(schema=1, cohorts={v:dict(common, modes=modes(v), cases=[]) for v in VARIANTS},
                codegen=[], run_order=[])
    with tempfile.TemporaryDirectory(prefix='axiom-saxpy-runtime-control-') as tmp:
        folder = Path(tmp)
        for ordinal, (n, repeats) in enumerate(CASES):
            for variant in variant_order(ordinal):
                x = folder/'case.ax';x.write_text(source(n, repeats, variant))
                oracle = expected(n, repeats)
                commands, binaries = {}, {}
                for mode, flags in modes(variant).items():
                    binary = folder/mode
                    if mode == 'cpp':
                        cmd = ['clang++-18', *flags, f'-DEXTENT={n}', f'-DREPEATS={repeats}', ROOT/CPP]
                        ircmd = [*cmd,'-S','-emit-llvm','-o','-']
                        ascmd = [*cmd,'-S','-o','-']
                    else:
                        cmd = [compiler, x, *flags]
                        ircmd = [*cmd,'--remarks','--emit-llvm']
                        ascmd = [*cmd,'--emit-asm']
                    subprocess.run([*cmd,'-o',binary],check=True,timeout=90)
                    commands[mode]=[binary];binaries[mode]=digest(binary.read_bytes())
                    if n in (32,2048):
                        ir = subprocess.run(ircmd,capture_output=True,text=True,check=True,timeout=90)
                        asm = subprocess.check_output(ascmd,text=True,timeout=90)
                        counts = organize_ir(ir.stdout,mode,variant)
                        data['codegen'].append(dict(n=n,variant=variant,mode=mode,source_sha256=digest(x.read_bytes()),
                            llvm=ir.stdout,llvm_sha256=digest(ir.stdout.encode()),asm=asm,asm_sha256=digest(asm.encode()),
                            remarks=ir.stderr,remarks_sha256=digest(ir.stderr.encode()),counts=counts))
                ref_binary=folder/'accepted'
                subprocess.run([reference,x,*modes(variant)['direct-unchecked'],'-o',ref_binary],check=True,timeout=90)
                ref=sample([ref_binary],oracle,core);ref['binary_sha256']=digest(ref_binary.read_bytes())
                runs=[hyperfine_samples(folder,mode,commands[mode],oracle,core) for mode in order(ordinal,variant)]
                data['cohorts'][variant]['cases'].append(dict(n=n,repeats=repeats,source_sha256=digest(x.read_bytes()),
                    expected_sha256=digest(oracle),binaries=binaries,reference=ref,mode_runs=runs))
                data['run_order'].append([n,variant])
                partial.write_text(json.dumps(data,separators=(',',':'))+'\n')
                print(f'PASS SAXPY {n=} {variant}: {len(runs)*(ROUNDS+1)} full outputs plus accepted',flush=True)
    with output.open('x') as stream:
        json.dump(data,stream,separators=(',',':'));stream.write('\n')
    partial.unlink()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compiler',type=Path,required=True)
    p.add_argument('--reference',type=Path,required=True)
    p.add_argument('--core',type=int,default=min(os.sched_getaffinity(0)))
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    record(a.compiler.resolve(),a.reference.resolve(),a.core,a.output.resolve())
