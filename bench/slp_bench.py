#!/usr/bin/env python3
"""Pair explicit SLP with default and late LLVM schedules on the same workload."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import tempfile

from boundary_bench import CASES, CPP, MODES as BOUNDARY_MODES, ROUNDS, digest, expected, host, revision, sample, source

ROOT = Path(__file__).resolve().parents[1]
MODES = {
    'cpp': BOUNDARY_MODES['cpp'],
    'default': BOUNDARY_MODES['graph-unchecked'],
    'slp': [*BOUNDARY_MODES['graph-unchecked'], '--ir-slp'],
    'late': [*BOUNDARY_MODES['graph-unchecked'], '--ir-unroll=late'],
    'slp-late': [*BOUNDARY_MODES['graph-unchecked'], '--ir-slp', '--ir-unroll=late'],
}
SOURCES = ('bench/slp_bench.py', 'bench/boundary_bench.py', CPP,
           'include/axiom/backend.hpp', 'src/backend/pipeline.cpp', 'src/driver/main.cpp')


def order(ordinal, round_id):
    modes = list(MODES)
    offset = (ordinal + round_id + 1) % len(modes)
    return modes[offset:] + modes[:offset]


def record(compiler, core, output):
    if core not in os.sched_getaffinity(0):
        raise ValueError('CPU is unavailable')
    if output.exists():
        raise FileExistsError(output)
    data = dict(schema=1, utc=datetime.now(timezone.utc).isoformat(),
                parent_revision=revision(ROOT), compiler_sha256=digest(compiler.read_bytes()),
                sources={name:digest((ROOT/name).read_bytes()) for name in SOURCES},
                host=host(core), modes=MODES, rounds=ROUNDS, warmups=1,
                cases=[], codegen={})
    with tempfile.TemporaryDirectory(prefix='axiom-slp-study-') as tmp:
        folder = Path(tmp)
        for ordinal,(n,repeats) in enumerate(CASES):
            ax = folder/'case.ax'; ax.write_text(source(n,repeats))
            oracle = expected(n,repeats)
            binaries = {}
            for mode,flags in MODES.items():
                binary = folder/mode
                if mode == 'cpp':
                    subprocess.run(['clang++-18', *flags, f'-DEXTENT={n}', f'-DREPEATS={repeats}',
                                    ROOT/CPP, '-o', binary], check=True)
                else:
                    subprocess.run([compiler, ax, *flags, '-o', binary], check=True)
                binaries[mode] = digest(binary.read_bytes())
                if n == 32:
                    if mode == 'cpp':
                        command = ['clang++-18', *flags, f'-DEXTENT={n}', f'-DREPEATS={repeats}', ROOT/CPP, '-S']
                        asm = subprocess.check_output([*command,'-o','-'], text=True)
                        ir = subprocess.check_output([*command,'-emit-llvm','-o','-'], text=True)
                    else:
                        asm = subprocess.check_output([compiler,ax,*flags,'--emit-asm'], text=True)
                        ir = subprocess.check_output([compiler,ax,*flags,'--emit-llvm'], text=True)
                    data['codegen'][mode] = dict(asm=asm,ir=ir,
                                                 asm_sha256=digest(asm.encode()),ir_sha256=digest(ir.encode()))
            rows=[]
            for r in range(-1,ROUNDS):
                for pos,mode in enumerate(order(ordinal,r)):
                    rows.append(dict(mode=mode,round=r,position=pos,**sample([folder/mode],oracle,core)))
            data['cases'].append(dict(n=n,repeats=repeats,source_sha256=digest(ax.read_bytes()),
                                      expected_sha256=digest(oracle),binaries=binaries,samples=rows))
            print(f'PASS SLP n={n}, {len(rows)} full outputs',flush=True)
            partial=output.with_suffix('.partial.json')
            partial.write_text(json.dumps(data,separators=(',',':'))+'\n')
    with output.open('x') as stream:
        json.dump(data,stream,separators=(',',':'))
        stream.write('\n')
    partial.unlink()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler',type=Path,required=True)
    parser.add_argument('--core',type=int,default=min(os.sched_getaffinity(0)))
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    record(args.compiler.resolve(),args.core,args.output.resolve())
