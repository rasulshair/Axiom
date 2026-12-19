#!/usr/bin/env python3
"""Control the C++ container choice in the existing boundary study."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import tempfile

from boundary_bench import CASES, CPP, MODES as BASE, ROUNDS, digest, expected, host, revision, sample, source
from unroll_bench import MODES as UNROLL

ROOT=Path(__file__).resolve().parents[1]
STACK='bench/cpp/boundary_array_saxpy.cpp'
MODES={
    'cpp-vector':BASE['cpp'],
    'cpp-array':BASE['cpp'],
    'direct':UNROLL['direct'],
    'graph':UNROLL['default'],
    'late':UNROLL['late'],
}
SOURCES=('bench/storage_bench.py','bench/boundary_bench.py','bench/unroll_bench.py',CPP,STACK)


def order(ordinal, round_id):
    modes=list(MODES)
    offset=(ordinal+round_id+1)%len(modes)
    return modes[offset:]+modes[:offset]


def record(compiler, core, output):
    if core not in os.sched_getaffinity(0):
        raise ValueError('CPU is unavailable')
    if output.exists():
        raise FileExistsError(output)
    record=dict(schema=1,utc=datetime.now(timezone.utc).isoformat(),revision=revision(ROOT),
                compiler_sha256=digest(compiler.read_bytes()),
                sources={p:digest((ROOT/p).read_bytes()) for p in SOURCES},
                host=host(core),size_tool=subprocess.check_output(["size","--version"],text=True).splitlines()[0],modes=MODES,rounds=ROUNDS,warmups=1,cases=[])
    with tempfile.TemporaryDirectory(prefix='axiom-storage-') as td:
        folder=Path(td)
        for ordinal,(n,repeats) in enumerate(CASES):
            ax=folder/'case.ax';ax.write_text(source(n,repeats))
            oracle=expected(n,repeats)
            artifacts={}
            for mode,flags in MODES.items():
                binary=folder/mode
                if mode.startswith('cpp'):
                    cpp=ROOT/(CPP if mode=='cpp-vector' else STACK)
                    cmd=['clang++-18',*flags,f'-DEXTENT={n}',f'-DREPEATS={repeats}',cpp]
                    subprocess.run([*cmd,'-o',binary],check=True)
                    if n==32:
                        asm=subprocess.check_output([*cmd,'-S','-o','-'],text=True)
                        ir=subprocess.check_output([*cmd,'-S','-emit-llvm','-o','-'],text=True)
                else:
                    cmd=[compiler,ax,*flags]
                    subprocess.run([*cmd,'-o',binary],check=True)
                    if n==32:
                        asm=subprocess.check_output([*cmd,'--emit-asm'],text=True)
                        ir=subprocess.check_output([*cmd,'--emit-llvm'],text=True)
                # Size output is kept verbatim with path normalized to mode.
                size=subprocess.check_output(['size','-A',binary],text=True).replace(str(binary),mode)
                artifact=dict(binary_sha256=digest(binary.read_bytes()),size=size,size_sha256=digest(size.encode()))
                if n==32:
                    artifact.update(asm=asm,ir=ir,asm_sha256=digest(asm.encode()),ir_sha256=digest(ir.encode()))
                artifacts[mode]=artifact
            rows=[]
            for round_id in range(-1,ROUNDS):
                for pos,mode in enumerate(order(ordinal,round_id)):
                    rows.append(dict(mode=mode,round=round_id,position=pos,**sample([folder/mode],oracle,core)))
            record['cases'].append(dict(n=n,repeats=repeats,source_sha256=digest(ax.read_bytes()),
                                        expected_sha256=digest(oracle),artifacts=artifacts,samples=rows))
            print(f'PASS storage n={n}, {len(rows)} full outputs',flush=True)
            partial=output.with_suffix('.partial.json')
            partial.write_text(json.dumps(record,separators=(',',':'))+'\n')
    with output.open('x') as out:
        json.dump(record,out,separators=(',',':'))
        out.write('\n')
    partial.unlink()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler',type=Path,required=True)
    parser.add_argument('--core',type=int,default=min(os.sched_getaffinity(0)))
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    record(args.compiler.resolve(),args.core,args.output.resolve())
