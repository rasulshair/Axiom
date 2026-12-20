"""Exercise order, contraction and exceptional f64 values in rectangular matvec."""
import argparse
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path
import subprocess
import tempfile

GRAPH = ['--via-ir', '--ir-cprop', '--ir-dse']
OPT = ['-O3', '--no-inline']
MODES = {
    'direct-o0': ['-O0'],
    'direct-o3': OPT,
    'direct-native': [*OPT, '-march=native'],
    'graph-o0': ['-O0', *GRAPH],
    'graph-o3': [*OPT, *GRAPH],
    'graph-slp': [*OPT, *GRAPH, '--ir-slp'],
    'graph-slp-native': [*OPT, '-march=native', *GRAPH, '--ir-slp'],
    'graph-slp-unchecked': [*OPT, *GRAPH, '--ir-slp', '--unchecked'],
    'graph-slp-none': [*OPT, *GRAPH, '--ir-slp', '--ir-unroll=none'],
    'graph-slp-late': [*OPT, *GRAPH, '--ir-slp', '--ir-unroll=late'],
}
# 1) Single column: separate multiply/add versus fused and signed zero.
# 2) Four columns: cancellation across four terms, plus infinities/NaN.
# 3) Nine columns: ordered reduction and odd strides past a vector boundary.
CASES = ((3, 1, 'rounding'), (7, 4, 'special'), (5, 9, 'tail'))


def inputs(rows, cols, pattern):
    if pattern == 'rounding':
        x = [1.0 - 2.0**-27]
        a = [[1.0 + 2.0**-27], [-0.0], [0.0]]
        y = [-1.0, -0.0, -0.0]
    elif pattern == 'special':
        x = [1.0, 1.0, 1.0, 1.0]
        a = [[1e20, 1., -1e20, 1.], [-0.]*4, [0.]*4,
             [math.inf, 1., 2., 3.], [-math.inf, 1., 2., 3.],
             [math.inf, -math.inf, 0., 0.], [math.nan, 1., 2., 3.]]
        y = [0., -0., -0., 0., 0., 0., 0.]
    elif pattern == 'tail':
        x = [1.]*cols
        a = [[(1e20, 1., -1e20, 3., 5.)[(k+i)%5] for k in range(cols)] for i in range(rows)]
        y = [float(i-2) for i in range(rows)]
    else:
        raise ValueError(pattern)
    assert len(a)==len(y)==rows and all(len(row)==len(x)==cols for row in a)
    return a, x, y


def model(rows, cols, pattern, reverse=False):
    a,x,y=inputs(rows,cols,pattern)
    for i in range(rows):
        for k in (range(cols-1,-1,-1) if reverse else range(cols)):
            product = a[i][k] * x[k]
            y[i] = y[i] + product
    return y


def canonical(values):
    # Exact binary64 including zero's sign; NaN payload/sign are not part of
    # the language contract and are not asserted.
    return ['nan' if math.isnan(v) else v.hex() for v in values]


def literal(v):
    if math.isnan(v):
        return '(0.0/0.0)'
    if math.isinf(v):
        return '(-1.0/0.0)' if v<0 else '(1.0/0.0)'
    return repr(v)


def source(rows, cols, pattern, column):
    a,x,y=inputs(rows,cols,pattern)
    outer,inner=('k','i') if column else ('i','k')
    ext={'i':rows,'k':cols}
    lines=[f'fn kernel(a:[f64;{rows},{cols}], x:[f64;{cols}], y:mut [f64;{rows}]) {{',
           f'    for {outer} in 0..{ext[outer]} {{',
           f'        for {inner} in 0..{ext[inner]} {{ y[i] = y[i] + a[i,k]*x[k]; }}',
           '    }','}','fn main()->i64 {',
           f'    let mut a:[f64;{rows},{cols}];', f'    let mut x:[f64;{cols}];',
           f'    let mut y:[f64;{rows}];']
    for i in range(rows):
        lines.extend(f'    a[{i},{k}] = {literal(a[i][k])};' for k in range(cols))
        lines.append(f'    y[{i}] = {literal(y[i])};')
    lines.extend(f'    x[{k}] = {literal(x[k])};' for k in range(cols))
    lines.extend(['    kernel(a,x,y);',f'    for i in 0..{rows} {{ print(y[i]); }}','    return 0;','}'])
    return '\n'.join(lines)+'\n'


def observe(compiler, path, binary, flags, want):
    subprocess.run([compiler,path,*flags,'-o',binary],check=True,timeout=30)
    run=subprocess.run([binary],capture_output=True,text=True,check=True,timeout=30)
    try:
        actual=canonical([float(s) for s in run.stdout.splitlines()])
    except ValueError as e:
        raise ValueError(f'malformed native output: {run.stdout!r}') from e
    if run.stderr or actual!=want:
        raise ValueError(f'native f64 mismatch {flags}: {actual} != {want}; {run.stderr}')
    binary.unlink()
    return dict(flags=flags,returncode=run.returncode,stdout=run.stdout,stderr=run.stderr)


def verify(compiler, reference=None):
    # Demonstrably reject wrong evaluation order, a fused result and a
    # positive zero in a lane that must remain negative zero.
    assert canonical(model(*CASES[0]))==['0x0.0p+0','-0x0.0p+0','0x0.0p+0']
    assert canonical(model(*CASES[1]))!=canonical(model(*CASES[1],reverse=True))
    assert canonical(model(*CASES[2]))!=canonical(model(*CASES[2],reverse=True))
    assert canonical([-2.0**-54])!=canonical([model(*CASES[0])[0]])
    entries=[]
    with tempfile.TemporaryDirectory(prefix='matvec-fp-') as tmp:
        work=Path(tmp); path=work/'kernel.ax';binary=work/'kernel'
        for rows,cols,pattern in CASES:
            want=canonical(model(rows,cols,pattern))
            for column in (False,True):
                s=source(rows,cols,pattern,column);path.write_text(s)
                modes={name:observe(compiler,path,binary,flags,want) for name,flags in MODES.items()}
                if reference:
                    modes['accepted-o0']=observe(reference,path,binary,['-O0'],want)
                entries.append(dict(rows=rows,cols=cols,pattern=pattern,column=column,
                                    source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                                    expected=want,modes=modes))
                print(f'PASS rectangular f64 {rows}x{cols} {pattern} column={column} {len(modes)} modes',flush=True)
        # Deliberately reverse the actual inner loop in a cancellation case.
        # The independent expected output must reject the resulting binary.
        rows,cols,pattern=CASES[1]
        changed=source(rows,cols,pattern,False).replace(
            f'for k in 0..{cols} {{ y[i]', f'for r in 0..{cols} {{ let k = {cols-1}-r; y[i]')
        path.write_text(changed)
        try:
            observe(compiler,path,binary,['-O0'],canonical(model(rows,cols,pattern)))
        except ValueError as error:
            if not str(error).startswith('native f64 mismatch'):
                raise
        else:
            raise ValueError('oracle accepted reversed native reduction')
        print('PASS ordered matvec oracle rejects reversed native reduction')
    return entries


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler',type=Path)
    parser.add_argument('--reference',type=Path)
    parser.add_argument('--evidence',type=Path)
    args=parser.parse_args()
    cases=verify(args.compiler.resolve(),args.reference.resolve() if args.reference else None)
    if args.evidence:
        if not args.reference or args.evidence.exists():
            raise ValueError('record requires accepted reference and a new output path')
        root=Path(__file__).resolve().parents[1]
        reference=args.reference.resolve()
        def revision(folder):
            return subprocess.check_output(['git','-C',folder,'rev-parse','HEAD'],text=True).strip()
        accepted='d0daefdde1502682b19a494c4e697a227745a6b8'
        if revision(reference.parents[2])!=accepted:
            raise ValueError('reference checkout is not the accepted revision')
        record=dict(schema=1,utc=datetime.now(timezone.utc).isoformat(),revision=revision(root),
                    accepted=accepted,compiler_sha256=hashlib.sha256(args.compiler.read_bytes()).hexdigest(),
                    reference_sha256=hashlib.sha256(reference.read_bytes()).hexdigest(),
                    generator_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                    cases=cases)
        args.evidence.write_text(json.dumps(record,indent=2)+'\n')
