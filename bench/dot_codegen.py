"""Archive static instruction shapes for the measured length 32 and 33 cases."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import subprocess
import tempfile

from boundary_bench import digest, revision
from dot_bench import CASES, CPP, MODES, ROOT, source

SHAPES = (32, 33)
NATIVE = ('cpp','direct-unchecked','graph-unchecked','graph-slp','graph-none','graph-late')
SOURCES = ('bench/dot_codegen.py','bench/dot_bench.py',CPP)


def hot_counts(text, mode):
    # Count static instructions between the two timer calls in the compiled
    # main function. This does not measure executed instruction counts.
    name = 'steady_clock' if mode=='cpp' else 'ax_clock'
    lines = text.splitlines()
    calls = [i for i,line in enumerate(lines) if re.match(r'^\s+callq?\s+',line) and name in line]
    if len(calls)!=2 or calls[0]>=calls[1]:
        raise ValueError('expected two timer calls')
    region=lines[calls[0]+1:calls[1]]
    ops=[m[1] for line in region if (m:=re.match(r'^\s+(v?(?:add|mul)(?:sd|pd))\s+',line))]
    return dict(scalar_add=sum(x.endswith('addsd') for x in ops),
                packed_add=sum(x.endswith('addpd') for x in ops),
                scalar_mul=sum(x.endswith('mulsd') for x in ops),
                packed_mul=sum(x.endswith('mulpd') for x in ops))


def record(compiler,output):
    data=dict(schema=1,utc=datetime.now(timezone.utc).isoformat(),revision=revision(ROOT),
              compiler_sha256=digest(compiler.read_bytes()),
              sources={p:digest((ROOT/p).read_bytes()) for p in SOURCES},cases=[])
    with tempfile.TemporaryDirectory(prefix='axiom-dot-codegen-') as d:
        path=Path(d)/'case.ax'
        for n,repeats in CASES:
            if n not in SHAPES: continue
            path.write_text(source(n,repeats))
            modes={}
            for mode in NATIVE:
                if mode=='cpp':
                    args=['clang++-18',*MODES[mode],f'-DEXTENT={n}',f'-DREPEATS={repeats}',ROOT/CPP,'-S','-o','-']
                else:
                    args=[compiler,path,*MODES[mode],'--emit-asm']
                asm=subprocess.check_output(args,text=True,timeout=60)
                modes[mode]=dict(asm=asm,sha256=digest(asm.encode()),counts=hot_counts(asm,mode))
            data['cases'].append(dict(n=n,repeats=repeats,source_sha256=digest(path.read_bytes()),modes=modes))
    with output.open('x') as out:
        json.dump(data,out,separators=(',',':'));out.write('\n')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compiler',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    record(a.compiler.resolve(),a.output.resolve())
