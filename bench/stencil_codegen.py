"""Capture the measured stencil's static native code, including outlined step."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import tempfile

from boundary_bench import digest, revision
from stencil_bench import CASES, MODES, ROOT, source

SHAPES=(8,32)
NATIVE=('direct-unchecked','graph-unchecked','graph-slp','graph-none','graph-late')
SOURCES=('bench/stencil_codegen.py','bench/stencil_bench.py')


def shape(asm):
    lines=asm.splitlines()
    times=[i for i,line in enumerate(lines)
           if re.match(r'^\s+callq?\s+ax_clock(?:@PLT)?\s*$',line)]
    if len(times)!=2 or times[0]>=times[1]:
        raise ValueError('expected two timer calls')
    caller=lines[times[0]+1:times[1]]
    calls=sum(bool(re.match(r'^\s+callq?\s+ax\.step\s*$',line)) for line in caller)
    # If step is outlined, account for the actual body rather than
    # incorrectly describing the caller-only timed window as scalar.
    if calls:
        starts=[i for i,line in enumerate(lines) if line=='ax.step:']
        if len(starts)!=1:
            raise ValueError('outlined step missing')
        end=next((i for i in range(starts[0]+1,len(lines))
                  if lines[i].startswith('.Lfunc_end')),None)
        if end is None:
            raise ValueError('outlined step missing end')
        kernel=lines[starts[0]+1:end]
    else:
        kernel=caller
    ops=[m.group(1) for line in kernel
         if (m:=re.match(r'^\s+([a-z][a-z0-9]+)(?:\s|$)',line))]
    return dict(outlined_step_calls=calls,static_instructions=len(ops),
                gather=sum('gather' in op for op in ops),
                scatter=sum('scatter' in op for op in ops),
                packed_add=sum(op in ('addpd','vaddpd') for op in ops),
                packed_mul=sum(op in ('mulpd','vmulpd') for op in ops))


def record(compiler,output):
    data=dict(schema=1,utc=datetime.now(timezone.utc).isoformat(),revision=revision(ROOT),
              compiler_sha256=digest(compiler.read_bytes()),
              sources={p:digest((ROOT/p).read_bytes()) for p in SOURCES},cases=[])
    with tempfile.TemporaryDirectory(prefix='axiom-stencil-codegen-') as tmp:
        p=Path(tmp)/'case.ax'
        for n,steps in CASES:
            if n not in SHAPES:continue
            p.write_text(source(n,steps))
            modes={}
            for mode in NATIVE:
                asm=subprocess.check_output([compiler,p,*MODES[mode],'--emit-asm'],
                                            text=True,timeout=60)
                modes[mode]=dict(asm=asm,sha256=digest(asm.encode()),shape=shape(asm))
            data['cases'].append(dict(n=n,repeats=steps,source_sha256=digest(p.read_bytes()),modes=modes))
    with output.open('x') as stream:
        json.dump(data,stream,separators=(',',':'));stream.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compiler',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    record(a.compiler.resolve(),a.output.resolve())
