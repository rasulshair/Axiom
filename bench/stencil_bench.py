#!/usr/bin/env python3
"""Matched repeated five-point stencil with exact scaled-integer output."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from boundary_bench import ACCEPTED, digest, revision, sample
from dot_bench import MODES, order
from matvec_bench import CAPTURE, ROUNDS, hyperfine_samples, machine

ROOT = Path(__file__).resolve().parents[1]
HEIGHT = 256  # interior rows; actual allocation includes a one-cell halo
CASES = tuple((n,10) for middle in (8,32,128) for n in (middle-1,middle,middle+1))
CPP = 'bench/cpp/repeated_stencil.cpp'
PYTHON = 'bench/python/repeated_stencil.py'
SOURCES = ('bench/stencil_bench.py','bench/dot_bench.py','bench/boundary_bench.py',
           'bench/matvec_bench.py',CPP,PYTHON)


def initial(i,j):
    return (7*i+11*j+3*i*j)%13-6


def check_shape(height,width,steps):
    # Convex stencil: |each value| <= 6. After step t the integer
    # numerator has denominator 8**t and magnitude <= 6*8**t.
    # Each numerator term and partial sum fits exact binary64 integers
    # because the sum of absolute coefficients is 8 (including signs).
    # The native loop updates two buffers per iteration.
    if (any(type(x) is not int or x<=0 for x in (height,width,steps)) or
            steps%2 or steps>16 or 6*8**steps >= 2**53):
        raise ValueError('positive dimensions and even exact binary64 step count required')


def oracle_grid(height,width,steps):
    check_shape(height,width,steps)
    # Keep integer numerators; fixed boundary values are scaled by the
    # new denominator on each step, not updated by the stencil itself.
    h,w=height+2,width+2
    grid=[[initial(i,j) for j in range(w)] for i in range(h)]
    for _ in range(steps):
        updated=[[8*x for x in row] for row in grid]
        for i in range(1,h-1):
            above,row,below=grid[i-1:i+2]
            for j in range(1,w-1):
                updated[i][j]=(4*row[j]+above[j]+below[j]+row[j-1]+row[j+1])
        grid=updated
    return grid


def expected(n,repeats):
    return ''.join(f'{x}\n' for row in oracle_grid(HEIGHT,n,repeats) for x in row).encode()


def source(n,repeats):
    check_shape(HEIGHT,n,repeats)
    h,w=HEIGHT+2,n+2
    return f'''fn step(a:[f64;{h},{w}], b:mut [f64;{h},{w}]) {{
    for i in 1..{h-1} {{
        for j in 1..{w-1} {{
            b[i,j]=(4.0*a[i,j]+a[i-1,j]+a[i+1,j]+a[i,j-1]+a[i,j+1])*0.125;
        }}
    }}
}}
fn main()->i64 {{
    let mut a:[f64;{h},{w}];
    let mut b:[f64;{h},{w}];
    for i in 0..{h} {{
        for j in 0..{w} {{
            a[i,j]=((7*i+11*j+3*i*j)%13-6) as f64;
            if i==0 || i=={h-1} || j==0 || j=={w-1} {{
                b[i,j]=a[i,j];
            }} else {{
                b[i,j]=0.0;
            }}
        }}
    }}
    let start=clock();
    for pair in 0..{repeats//2} {{ step(a,b); step(b,a); }}
    print(clock()-start);
    for i in 0..{h} {{
        for j in 0..{w} {{ print(a[i,j]*{8**repeats}.0); }}
    }}
    return 0;
}}
'''


def record(compiler,reference,core,output):
    if core not in os.sched_getaffinity(0) or revision(reference.parents[2])!=ACCEPTED:
        raise ValueError('unavailable core or unverified accepted checkout')
    partial=output.with_suffix('.partial.json')
    if output.exists() or partial.exists():
        raise FileExistsError('choose unused output and partial paths')
    data=dict(schema=1,utc=datetime.now(timezone.utc).isoformat(),revision=revision(ROOT),
              accepted=ACCEPTED,compiler_sha256=digest(compiler.read_bytes()),
              reference_sha256=digest(reference.read_bytes()),
              sources={p:digest((ROOT/p).read_bytes()) for p in SOURCES},host=machine(core),
              capture_source=CAPTURE,capture_sha256=digest(CAPTURE.encode()),modes=MODES,
              rounds=ROUNDS,warmups=1,cases=[])
    with tempfile.TemporaryDirectory(prefix='axiom-stencil-') as tmp:
        folder=Path(tmp)
        for ordinal,(n,repeats) in enumerate(CASES):
            ax=folder/'case.ax'
            ax.write_text(source(n,repeats))
            oracle=expected(n,repeats)
            commands,binaries={},{}
            for mode,flags in MODES.items():
                binary=folder/mode
                if mode in ('python','numpy'):
                    commands[mode]=[sys.executable,ROOT/PYTHON,mode,n,repeats]
                    continue
                if mode=='cpp':
                    cmd=['clang++-18',*flags,f'-DHEIGHT={HEIGHT}',f'-DEXTENT={n}',
                         f'-DSTEPS={repeats}',ROOT/CPP]
                else:
                    cmd=[compiler,ax,*flags]
                subprocess.run([*cmd,'-o',binary],check=True,timeout=60)
                commands[mode]=[binary]
                binaries[mode]=digest(binary.read_bytes())
            ref_binary=folder/'accepted'
            subprocess.run([reference,ax,*MODES['direct-unchecked'],'-o',ref_binary],
                           check=True,timeout=60)
            ref=sample([ref_binary],oracle,core)
            ref['binary_sha256']=digest(ref_binary.read_bytes())
            runs=[hyperfine_samples(folder,mode,commands[mode],oracle,core)
                  for mode in order(ordinal)]
            data['cases'].append(dict(n=n,repeats=repeats,
                                      source_sha256=digest(ax.read_bytes()),
                                      expected_sha256=digest(oracle),binaries=binaries,
                                      reference=ref,mode_runs=runs))
            partial.write_text(json.dumps(data,separators=(',',':'))+'\n')
            print(f'PASS stencil {HEIGHT}x{n} interior, {repeats} steps: '
                  f'{len(runs)*(ROUNDS+1)} full outputs plus accepted',flush=True)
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
