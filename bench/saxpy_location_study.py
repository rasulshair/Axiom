#!/usr/bin/env python3
"""Locate vectorization diagnostics on previously timed SAXPY binaries."""
import argparse
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import re
import subprocess
import tempfile

from boundary_bench import digest, parse_output, revision
from saxpy_runtime_control import CASES, VARIANTS, expected, modes, organize_ir, source

ROOT = Path(__file__).resolve().parents[1]
LENGTHS = (31, 32, 33)
SOURCE_FILES = ("bench/saxpy_location_study.py", "bench/saxpy_runtime_control.py",
                "bench/boundary_bench.py")
TIMINGS = ROOT / "metrics/verification/saxpy-runtime-control.json"


def regions(program):
    lines = program.splitlines()
    init = next(i for i,line in enumerate(lines,1) if 'a[i] = ' in line) - 1
    return {line: ('kernel' if line <= 3 else
                   'initialization' if init <= line <= init + 3 else
                   'repeat' if 'for rep ' in lines[line-1] else
                   'output' if 'print(b[i])' in lines[line-1] else
                   'other') for line in range(1,len(lines)+1)}


def classify(remarks, program):
    locations=regions(program)
    entries=[]
    for line in remarks.splitlines():
        if not line.startswith(('loop-vectorize ','slp-vectorizer ')):
            raise ValueError('unexpected compiler diagnostic')
        m=re.search(r' \[source case\.ax:(\d+):(\d+)\]$',line)
        if m:
            row,col=map(int,m.groups())
            if row not in locations or not 1 <= col <= len(program.splitlines()[row-1].encode()):
                raise ValueError('invalid source anchor')
            region=locations[row]
        elif line.endswith('[source unavailable]'):
            row=col=None;region='unavailable'
        else:
            raise ValueError('missing source anchor marker')
        entries.append(dict(text=line,line=row,column=col,region=region))
    return entries


def run(cmd):
    return subprocess.run(cmd,capture_output=True,check=True,timeout=90)


def record(compiler, baseline, output):
    if output.exists():
        raise FileExistsError(output)
    timed=json.loads(TIMINGS.read_bytes())
    old=timed['cohorts']['constant']
    old_sha=digest(baseline.read_bytes())
    if old_sha!=old['compiler_sha256']:
        raise ValueError('baseline is not the compiler used for the recorded timing cohort')
    runtime_sha=digest((compiler.parent/'libaxiom_rt.a').read_bytes())
    if runtime_sha!=digest((baseline.parent/'libaxiom_rt.a').read_bytes()):
        raise ValueError('runtime archive differs from the recorded compiler build')
    rows=[]
    with tempfile.TemporaryDirectory(prefix='axiom-location-study-') as tmp:
        folder=Path(tmp)
        for n in LENGTHS:
            repeats=dict(CASES)[n]
            for variant in VARIANTS:
                prior=next(r for r in timed['cohorts'][variant]['cases'] if r['n']==n)
                program=source(n,repeats,variant)
                assert digest(program.encode())==prior['source_sha256']
                path=folder/'case.ax';path.write_text(program)
                for mode,flags in modes(variant).items():
                    if mode=='cpp':
                        continue
                    base=[compiler,path,*flags]
                    ir=run([*base,'--emit-llvm'])
                    located=run([*base,'--remarks','--emit-llvm'])
                    asm=run([*base,'--emit-asm'])
                    located_asm=run([*base,'--remarks','--emit-asm'])
                    assert ir.stdout==located.stdout and asm.stdout==located_asm.stdout
                    assert not ir.stderr and not asm.stderr
                    old_base=[baseline,path,*flags]
                    old_ir=run([*old_base,'--emit-llvm'])
                    old_asm=run([*old_base,'--emit-asm'])
                    assert not old_ir.stderr and not old_asm.stderr
                    assert old_ir.stdout==ir.stdout and old_asm.stdout==asm.stdout
                    assert located.stderr==located_asm.stderr
                    binaries=[]
                    for name,extra in [('plain',[]),('located',['--remarks'])]:
                        binary=folder/name
                        run([*base,*extra,'-o',binary])
                        binaries.append(digest(binary.read_bytes()))
                    assert binaries[0]==binaries[1], 'remarks changed generated executable'
                    result=run([folder/'located'])
                    assert not result.stderr
                    parse_output(result.stdout,expected(n,repeats))
                    prior_binary=prior['binaries'][mode]
                    old_binary=folder/'baseline'
                    run([*old_base,'-o',old_binary])
                    old_binary_sha=digest(old_binary.read_bytes())
                    assert old_binary_sha==prior_binary==binaries[0], 'different executable from historical timed cohort'
                    rows.append(dict(n=n,variant=variant,mode=mode,flags=flags,
                        source_sha256=digest(program.encode()),prior_binary_sha256=prior_binary,
                        baseline_binary_sha256=old_binary_sha,baseline_ir_sha256=digest(old_ir.stdout),
                        baseline_asm_sha256=digest(old_asm.stdout),
                        binary_sha256=binaries[0],same_timed_binary=binaries[0]==prior_binary,
                        output=result.stdout.decode(),output_sha256=digest(result.stdout),
                        whole_module_counts=dict(scalar_fadd=len(re.findall(r'\bfadd double ',ir.stdout.decode())),
                          vector_fadd=len(re.findall(r'\bfadd <\d+ x double>',ir.stdout.decode()))),
                        llvm=ir.stdout.decode(),llvm_sha256=digest(ir.stdout),
                        asm=asm.stdout.decode(),asm_sha256=digest(asm.stdout),
                        remarks=classify(located.stderr.decode(),program),
                        static_counts=organize_ir(ir.stdout.decode(),mode,variant)))
                    print(f"PASS {n=} {variant=} {mode=} binary match to timed cohort {binaries[0]==prior_binary}",flush=True)
    payload=dict(schema=1,utc=datetime.now(timezone.utc).isoformat(),revision=revision(ROOT),
                 compiler_sha256=digest(compiler.read_bytes()),baseline_compiler_sha256=old_sha,
                 runtime_sha256=runtime_sha,timings_sha256=digest(TIMINGS.read_bytes()),
                 sources={p:digest((ROOT/p).read_bytes()) for p in SOURCE_FILES},rows=rows)
    output.write_bytes(gzip.compress((json.dumps(payload,separators=(',',':'))+'\n').encode(),mtime=0))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compiler',required=True,type=Path)
    p.add_argument('--baseline',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args()
    record(a.compiler.resolve(),a.baseline.resolve(),a.output.resolve())
