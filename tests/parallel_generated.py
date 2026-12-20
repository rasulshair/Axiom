"""Deterministic native differential programs for independent and dependent loops."""
import argparse
import hashlib
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import tempfile

SHAPES=(1,7,8,9,17,31,32,33,257,8193)
KINDS=('map','overwrite','same-array','shift','forward','dynamic','reduction','trap')
SMALL_SHAPES=(1,7,8,9,17,33)
MODES={
    'direct-o3':('-O3',),
    'serial-graph':('--via-ir','--parallel-workers','1','-O3'),
    'parallel-o0':('--via-ir','--parallel-workers','4','-O0'),
    'parallel-o3':('--via-ir','--parallel-workers','4','-O3'),
    'parallel-passes':('--via-ir','--parallel-workers','4','--ir-cprop','--ir-dse','-O3'),
}
def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()

def case(kind,n,serial):
    bias=serial%9-4
    scale=serial%7+1
    offset=serial%5+1
    p=serial%5+3;q=serial%7+2
    a=[i%p-offset for i in range(n)]
    b=[i%q-2 for i in range(n)]
    init=f'for i in 0..{n}{{a[i]=(i%{p}-{offset}) as f64;}}'
    init_b=f'for i in 0..{n}{{b[i]=(i%{q}-2) as f64;}}'
    array=f'[f64;{n}]'
    decl=f'let mut a:{array};'
    prints=lambda name:f'for i in 0..{n}{{print({name}[i]);}}'
    lines=lambda values:''.join(f'{x}\n' for x in values)
    prologue=''
    eligible=False
    trap=False
    if kind=='map':
        prologue=f'''fn k(a:{array},b:{array},y:mut {array},z:mut {array}){{
for i in 0..{n}{{y[i]=(a[i]+({bias}.0))*{scale}.0-b[i];z[i]=-(a[i]*{offset}.0+b[i]);}}
}}'''
        body=decl+f'let mut b:{array};let mut y:{array};let mut z:{array};'+init+init_b+'k(a,b,y,z);'+prints('y')+prints('z')
        expected=lines([(x+bias)*scale-y for x,y in zip(a,b)])+lines(['-0' if x*offset+y==0 else -(x*offset+y) for x,y in zip(a,b)])
        eligible=True
    elif kind=='overwrite':
        prologue=f'''fn k(a:{array},y:mut {array}){{
for i in 0..{n}{{y[i]=a[i]+({bias}.0);y[i]=a[i]*{scale}.0-({offset}.0);}}
}}'''
        body=decl+f'let mut y:{array};'+init+'k(a,y);'+prints('y')
        expected=lines([x*scale-offset for x in a])
        eligible=True
    elif kind in ('same-array','forward'):
        prologue=f'fn k(a:{array},y:mut {array}){{for i in 0..{n}{{y[i]=a[i]+({bias}.0);}}}}'
        if kind=='forward':
            prologue+=f'fn relay(a:{array},y:mut {array}){{k(a,y);}}'
        body=decl+init+('relay(a,a);' if kind=='forward' else 'k(a,a);')+prints('a')
        expected=lines([x+bias for x in a])
    elif kind=='shift':
        prologue=f'fn k(a:{array},y:mut {array}){{for i in 1..{n}{{y[i]=a[i-1]+{scale}.0;}}}}'
        body=decl+init+'k(a,a);'+prints('a')
        expected=lines([a[0]+i*scale for i in range(n)])
    elif kind=='dynamic':
        prologue=f'fn k(a:{array},y:mut {array},m:i64){{for i in 0..m{{y[i]=a[i]+({bias}.0);}}}}'
        body=decl+f'let mut y:{array};'+init+f'k(a,y,{n-1});'+prints('y')
        expected=lines([x+bias if i<n-1 else 0 for i,x in enumerate(a)])
    elif kind=='reduction':
        prologue=f'fn k(a:{array})->f64{{let mut s=0.0;for i in 0..{n}{{s=s+a[i];}}return s;}}'
        body=decl+init+'print(k(a));';expected=lines([sum(a)])
    elif kind=='trap':
        prologue=f'fn k(a:{array},y:mut {array}){{for i in 0..{n+1}{{y[i]=a[i];}}}}'
        body=decl+f'let mut y:{array};'+init+'print(99);k(a,y);'
        expected='99\n';trap=True
    else:raise ValueError(kind)
    return prologue+'\nfn main()->i64{'+body+'return 0;}\n',expected,eligible,trap

def oracle_error(source,n,trap):
    # The checked left-hand target index is evaluated before the RHS.
    if not trap:
        return ''
    col=source.splitlines()[0].index('y[i]')+3
    return f'axiom:1:{col}: index {n} outside [0, {n})\n'

def cases():
    for kind in KINDS:
        for n in SHAPES if kind in ('map','overwrite') else SMALL_SHAPES:
            yield kind,n

def run(axc,raw_dir=None):
    records=[]
    with tempfile.TemporaryDirectory(prefix='axiom-generated-parallel-') as folder:
        root=Path(folder);src=root/'case.ax';exe=root/'case'
        if raw_dir:
            raw_dir.mkdir(parents=True,exist_ok=False)
        for ordinal,(kind,n) in enumerate(cases()):
            source,expected,eligible,trap=case(kind,n,ordinal)
            expected_error=oracle_error(source,n,trap)
            src.write_text(source)
            ir=subprocess.run([axc,str(src),'--via-ir','--parallel-workers','4','-O0','--emit-llvm'],
                              capture_output=True,text=True,timeout=30,check=True)
            marker='@ax.parallel.k.' in ir.stdout
            if marker!=eligible or ir.stderr:
                raise AssertionError((kind,n,'unexpected legality outcome',marker,eligible,ir.stderr))
            prefix=f'{ordinal:02d}-{kind}-{n}'
            if raw_dir:
                (raw_dir/f'{prefix}.ax').write_text(source)
                (raw_dir/f'{prefix}.ll').write_text(ir.stdout)
            mode_info=[]
            for mode,flags in MODES.items():
                build=subprocess.run([axc,str(src),*flags,'-o',str(exe)],
                                     capture_output=True,text=True,timeout=30,check=True)
                if build.stderr:raise AssertionError((kind,n,mode,build.stderr))
                result=subprocess.run([str(exe)],capture_output=True,text=True,timeout=30)
                if raw_dir:
                    (raw_dir/f'{prefix}-{mode}.stdout').write_text(result.stdout)
                    (raw_dir/f'{prefix}-{mode}.stderr').write_text(result.stderr)
                if result.stdout!=expected:
                    raise AssertionError((kind,n,mode,'wrong full output',result.stdout[:100],expected[:100],result.stderr))
                if result.returncode!=(2 if trap else 0) or result.stderr!=expected_error:
                    raise AssertionError((kind,n,mode,'wrong checked diagnostic/exit',result.returncode,result.stderr,expected_error))
                mode_info.append(dict(mode=mode,returncode=result.returncode,stdout_sha256=digest(result.stdout),
                                      stderr_sha256=digest(result.stderr)))
            records.append(dict(kind=kind,n=n,ordinal=ordinal,source_sha256=digest(source),
                                expected_sha256=digest(expected),eligible=eligible,outlined=marker,trap=trap,
                                ir_sha256=digest(ir.stdout),diagnostic=expected_error,modes=mode_info))
    if len({r['source_sha256'] for r in records})!=len(records):raise AssertionError('duplicate generated program')
    return records

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('compiler',type=Path)
    parser.add_argument('--record',type=Path)
    parser.add_argument('--raw-dir',type=Path)
    args=parser.parse_args()
    records=run(str(args.compiler.resolve()),args.raw_dir)
    if args.record:
        header=dict(kind='header',schema=1,utc=datetime.now(timezone.utc).isoformat(),
                    revision=subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),
                    compiler_sha256=hashlib.sha256(args.compiler.read_bytes()).hexdigest(),
                    generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    modes={name:list(flags) for name,flags in MODES.items()},cases=len(records))
        with args.record.open('x') as out:
            for row in [header,*records]:out.write(json.dumps(row,separators=(',',':'))+'\n')
    print(f'PASS {len(records)} distinct generated programs across {len(MODES)} native modes; exact full outputs and trap diagnostics')
