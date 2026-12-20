"""Compare every stencil step against ordered binary64 operations."""
import argparse
from datetime import datetime, timezone
import hashlib
import math
import json
from pathlib import Path
import subprocess
import tempfile

from ir_matvec_fp import canonical, literal, observe

ROOT=Path(__file__).resolve().parents[1]
ACCEPTED='d0daefdde1502682b19a494c4e697a227745a6b8'
GRAPH=['--via-ir','--ir-cprop','--ir-dse']
NATIVE=['-O3','-march=native']
MODES={
    'direct-o0':['-O0'],
    'direct-o3':['-O3'],
    'direct-native':NATIVE,
    'direct-unchecked':[*NATIVE,'--unchecked'],
    'graph-o0':['-O0',*GRAPH],
    'graph-native':[*NATIVE,*GRAPH],
    'graph-unchecked':[*NATIVE,*GRAPH,'--unchecked'],
    'graph-slp':[*NATIVE,*GRAPH,'--unchecked','--ir-slp'],
    'graph-none':[*NATIVE,*GRAPH,'--unchecked','--ir-unroll=none'],
    'graph-late':[*NATIVE,*GRAPH,'--unchecked','--ir-unroll=late'],
    'graph-slp-none':[*NATIVE,*GRAPH,'--unchecked','--ir-slp','--ir-unroll=none'],
    'graph-slp-late':[*NATIVE,*GRAPH,'--unchecked','--ir-slp','--ir-unroll=late'],
}
CASES=((1,1,'cancellation',1),(1,2,'zero',2),(2,3,'subnormal',2),
       (3,7,'exceptional',3),(3,8,'mixed',2),(4,9,'tail',4))
SOURCES=('tests/ir_stencil_fp.py','tests/ir_matvec_fp.py')


def inputs(h,w,pattern):
    if pattern=='cancellation':
        return [[0.,1e20,0.],[-1e20,0.,1.],[0.,1.,0.]]
    if pattern=='zero':
        return [[-0.,-0.,-0.,-0.],[-0.,-0.,-0.,0.],[-0.,-0.,-0.,-0.]]
    tiny=math.ldexp(1.,-1074)
    if pattern=='subnormal':
        vals=(8*tiny,-3*tiny,tiny,-tiny,0.,-0.,2.0**-1022)
    elif pattern=='exceptional':
        vals=(0.,1.,math.inf,-math.inf,math.nan,-0.,-3.,1e308,-1e308)
    elif pattern=='mixed':
        vals=(1e20,1.,-1e20,1.,3.,-0.,2.0**-53,1e-200)
    elif pattern=='tail':
        vals=(1e200,1e-200,-1e200,7.,-3.,-0.,0.,1.,2.0**-1022)
    else:
        raise ValueError(pattern)
    return [[vals[(5*i+3*j+i*j)%len(vals)] for j in range(w+2)] for i in range(h+2)]


def model(h,w,pattern,steps,reordered=False):
    grid=inputs(h,w,pattern)
    assert len(grid)==h+2 and all(len(row)==w+2 for row in grid)
    out=[]
    for _ in range(steps):
        updated=[row[:] for row in grid]
        for i in range(1,h+1):
            for j in range(1,w+1):
                v=4.0*grid[i][j]
                order=((i-1,j),(i+1,j),(i,j-1),(i,j+1))
                if reordered:order=(order[0],order[2],order[1],order[3])
                for y,x in order:
                    v=v+grid[y][x]
                updated[i][j]=v*0.125
        grid=updated
        out.extend(v for row in grid for v in row)
    return out


def source(h,w,pattern,steps,reordered=False):
    grid=inputs(h,w,pattern);h+=2;w+=2
    terms='a[i-1,j]+a[i+1,j]+a[i,j-1]+a[i,j+1]'
    if reordered:terms='a[i-1,j]+a[i,j-1]+a[i+1,j]+a[i,j+1]'
    lines=[f'fn step(a:[f64;{h},{w}], b:mut [f64;{h},{w}]) {{',
           f'    for i in 1..{h-1} {{ for j in 1..{w-1} {{',
           f'        b[i,j]=(4.0*a[i,j]+{terms})*0.125;',
           '    } }','}',f'fn dump(a:[f64;{h},{w}]) {{',
           f'    for i in 0..{h} {{ for j in 0..{w} {{ print(a[i,j]); }} }}','}',
           'fn main()->i64 {',f'    let mut a:[f64;{h},{w}];',
           f'    let mut b:[f64;{h},{w}];']
    for i in range(h):
        for j in range(w):
            lines.append(f'    a[{i},{j}]={literal(grid[i][j])};')
            if i in (0,h-1) or j in (0,w-1):
                lines.append(f'    b[{i},{j}]=a[{i},{j}];')
    if steps//2:
        lines.append(f'    for pair in 0..{steps//2} {{ step(a,b); dump(b); step(b,a); dump(a); }}')
    if steps%2:
        lines.append('    step(a,b); dump(b);')
    lines.extend(['    return 0;','}'])
    return '\n'.join(lines)+'\n'


def digest(b):
    return hashlib.sha256(b).hexdigest()


def revision(root):
    return subprocess.check_output(['git','-C',root,'rev-parse','HEAD'],text=True).strip()


def verify(compiler,reference=None):
    entries=[]
    with tempfile.TemporaryDirectory(prefix='stencil-fp-') as tmp:
        path=Path(tmp)/'stencil.ax';binary=Path(tmp)/'stencil'
        for h,w,pattern,steps in CASES:
            want=canonical(model(h,w,pattern,steps))
            path.write_text(source(h,w,pattern,steps))
            modes={name:observe(compiler,path,binary,flags,want) for name,flags in MODES.items()}
            if reference:
                modes['accepted-o0']=observe(reference,path,binary,['-O0'],want)
            entries.append(dict(h=h,w=w,pattern=pattern,steps=steps,source_sha256=digest(path.read_bytes()),
                                expected=want,modes=modes))
            print(f'PASS precision stencil {h}x{w} {pattern}, {steps} steps, {len(modes)} modes',flush=True)
        case=CASES[0];path.write_text(source(*case,reordered=True))
        try:
            observe(compiler,path,binary,['-O0'],canonical(model(*case)))
        except ValueError as e:
            if not str(e).startswith('native f64 mismatch'):raise
        else:raise ValueError('oracle accepted reordered native stencil')
        print('PASS precision stencil oracle rejects reordered native neighbor addition')
    return entries


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('compiler',type=Path)
    p.add_argument('--reference',type=Path)
    p.add_argument('--evidence',type=Path)
    a=p.parse_args()
    if a.reference and revision(a.reference.resolve().parents[2])!=ACCEPTED:
        raise ValueError('reference checkout is not accepted revision')
    if a.evidence and (not a.reference or a.evidence.exists()):
        raise ValueError('record requires reference and unused evidence path')
    rows=verify(a.compiler.resolve(),a.reference.resolve() if a.reference else None)
    if a.evidence:
        record=dict(schema=1,utc=datetime.now(timezone.utc).isoformat(),revision=revision(ROOT),
                    accepted=ACCEPTED,compiler_sha256=digest(a.compiler.read_bytes()),
                    reference_sha256=digest(a.reference.read_bytes()),
                    sources={p:digest((ROOT/p).read_bytes()) for p in SOURCES},cases=rows)
        with a.evidence.open('x') as file:json.dump(record,file,separators=(',',':'));file.write('\n')
