#!/usr/bin/env python3
"""Independent expected-output checks for the opt-in initialization-store proof."""
from pathlib import Path
import argparse
import hashlib
import json
import re
import subprocess
import tempfile

prefix = 'fn change(a: mut [f64; 4]) { a[3] = 7.0; }\n'
base = 'let mut a:[f64;4]; '
CASES = [
    ('literal', '', base+'for i in 0..4 {a[i]=1.0;} a[3]=1.0; print(a[3]);', 1, '1\n'),
    ('integer-formula', '', base+'for i in 0..4 {a[i]=(i%3-1) as f64;} a[3]=-1.0; print(a[3]);', 1, '-1\n'),
    ('partial-in-range', '', base+'for i in 1..3 {a[i]=5.0;} a[2]=5.0; print(a[2]);', 1, '5\n'),
    ('partial-outside', '', base+'for i in 0..3 {a[i]=5.0;} a[3]=5.0; print(a[3]);', 0, '5\n'),
    ('empty', '', base+'for i in 4..4 {a[i]=1.0;} a[3]=1.0; print(a[3]);', 0, '1\n'),
    ('different-value', '', base+'for i in 0..4 {a[i]=1.0;} a[3]=2.0; print(a[3]);', 0, '2\n'),
    ('negative-zero', '', base+'for i in 0..4 {a[i]=0.0;} a[3]=-0.0; print(a[3]);', 0, '-0\n'),
    ('same-negative-zero', '', base+'for i in 0..4 {a[i]=-0.0;} a[3]=-0.0; print(a[3]);', 1, '-0\n'),
    ('call-clobber', prefix, base+'for i in 0..4 {a[i]=1.0;} change(a); a[3]=1.0; print(a[3]);', 0, '1\n'),
    ('write-clobber', '', base+'for i in 0..4 {a[i]=1.0;} a[3]=9.0; a[3]=1.0; print(a[3]);', 0, '1\n'),
    ('branch-body', '', base+'for i in 0..4 {if i<3 {a[i]=2.0;} else {a[i]=7.0;}} a[3]=2.0; print(a[3]);', 0, '2\n'),
    ('duplicate-loop-write', '', base+'for i in 0..4 {a[i]=2.0; a[i]=7.0;} a[3]=2.0; print(a[3]);', 0, '2\n'),
    ('unknown-bound', 'fn fill(n:i64)->f64 { '+base+'for i in 0..n {a[i]=1.0;} a[3]=1.0; return a[3]; }', 'print(fill(4));', 0, '1\n'),
    ('parameter-array', 'fn fill(a:mut [f64;4]) {for i in 0..4 {a[i]=1.0;} a[3]=1.0;}', base+'fill(a); print(a[3]);', 0, '1\n'),
    ('runtime-invariant', 'fn fill(bias:i64)->f64 { '+base+'for i in 0..4 {a[i]=(i%3+bias) as f64;} a[3]=bias as f64; return a[3];}', 'print(fill(-7)); print(fill(9));', 1, '-7\n9\n'),
    ('runtime-changed', '', base+'let mut x=1; for i in 0..4 {a[i]=x as f64;} x=2; a[3]=x as f64; print(a[3]);', 0, '2\n'),
    ('two-arrays', '', base+'let mut b:[f64;4]; for i in 0..4 {a[i]=1.0; b[i]=2.0;} a[3]=1.0; b[3]=2.0; print(a[3]+b[3]);', 2, '3\n'),
    ('unknown-float', 'fn fill(x:f64)->f64 { '+base+'for i in 0..4 {a[i]=x;} a[2]=x; return a[2];}', 'print(fill(-0.0)); print(fill(1.0/0.0));', 1, '-0\ninf\n'),
    ('different-snapshots', '', base+'let mut x=1.0; let old=x; for i in 0..4 {a[i]=old;} x=2.0; a[3]=x; print(a[3]);', 0, '2\n'),
    ('alias-wrapper', 'fn fill(a:mut [f64;4],b:mut [f64;4]) {for i in 0..4 {a[i]=1.0; b[i]=2.0;} a[3]=1.0;}', base+'fill(a,a); print(a[3]);', 0, '1\n'),
    ('multiply-formula', '', base+'for i in 0..4 {a[i]=(i*2+1) as f64;} a[3]=7.0; print(a[3]);', 1, '7\n'),
    ('exact-decimal', '', base+'for i in 0..4 {a[i]=-2.25;} a[3]=-2.25; print(a[3]);', 1, '-2.25\n'),
    ('float-arithmetic-unknown', '', base+'for i in 0..4 {a[i]=(i as f64)*0.0;} a[3]=0.0; print(a[3]);', 0, '0\n'),
    ('inexact-integer-conversion', '', base+'for i in 0..4 {a[i]=9007199254740993 as f64;} a[3]=9007199254740992.0; print(a[3]);', 0, '9007199254740992\n'),
    ('loop-call', 'fn note(i:i64)->i64 {return i;}', base+'for i in 0..4 {a[i]=note(i) as f64;} a[3]=3.0; print(a[3]);', 0, '3\n'),
    ('nested-lifetime', '', 'for r in 0..2 {'+base+'for i in 0..4 {a[i]=1.0;} a[3]=1.0; print(a[3]);}', 1, '1\n1\n'),
    ('heap-local', '', 'let mut a:[f64;8200]; for i in 8199..8200 {a[i]=2.0;} a[8199]=2.0; print(a[8199]);', 1, '2\n'),
    ('rank-two', '', 'let mut a:[f64;2,2]; for i in 0..2 {a[i,1]=1.0;} a[1,1]=1.0; print(a[1,1]);', 0, '1\n'),
]


def run(args, **kwargs):
    return subprocess.run([str(a) for a in args], capture_output=True, text=True, timeout=45, **kwargs)



def signed_i64(n):
    """Independent two's-complement model (Python integers do not overflow)."""
    unsigned = n % (1 << 64)
    return unsigned if unsigned < (1 << 63) else unsigned - (1 << 64)


def signed_remainder(n, divisor):
    # Axiom truncates signed division toward zero; Python's % alone differs.
    assert divisor and (n, divisor) != (-(1 << 63), -1)
    return (-1 if n < 0 else 1) * (abs(n) % abs(divisor))


def zero_tree(depth):
    return '0' if depth == 0 else '('+zero_tree(depth-1)+'+'+zero_tree(depth-1)+')'


def boundary_cases():
    high, low = (1 << 63)-1, -(1 << 63)
    # All four outputs are checked, including the element before and after
    # wraparound. The proof cannot use overflowing host signed arithmetic.
    for name, expr, model, idx in (
        ('wrap-add', '(9223372036854775807+i)', lambda i: high+i, 1),
        ('wrap-sub', '(-9223372036854775808-i)', lambda i: low-i, 1),
        ('wrap-mul', '(9223372036854775807*i)', lambda i: high*i, 2),
    ):
        values = [signed_remainder(signed_i64(model(i)), 7) for i in range(4)]
        text = (f'fn main()->i64 {{\n    let mut a:[f64;4];\n'
                f'    for i in 0..4 {{ a[i]=({expr}%7) as f64; }}\n'
                f'    a[{idx}]={values[idx]}.0;\n'
                '    for j in 0..4 { print(a[j]); }\n    return 0;\n}\n')
        yield name, text, 0, (0, ''.join(f'{v}\n' for v in values), '')
    # The first invalid remainder must trap in the loop, before the later
    # redundant-looking write or print. Preserve earlier stdout and location.
    for name, expr in (('loop-rem-zero', '7%(i-1)'),
                       ('loop-rem-overflow', '-9223372036854775808%(i-2)')):
        line = f'    for i in 0..4 {{ a[i]=({expr}) as f64; }}'
        text = ('fn main()->i64 {\n    let mut a:[f64;4];\n    print(42);\n'+line+
                '\n    a[1]=0.0;\n    print(a[1]);\n    return 0;\n}\n')
        yield name, text, 0, (2, '42\n',
                             f'axiom:4:{line.index("%")+1}: invalid i64 division\n')
    # A balanced expression stays within the parser depth bound while
    # exceeding the proof evaluator's work budget. Refusal must be harmless.
    text = ('fn main()->i64 {\n    let mut a:[f64;4];\n'+
            f'    for i in 0..4 {{ a[i]=(i+{zero_tree(7)}) as f64; }}\n'
            '    a[2]=2.0;\n    for j in 0..4 { print(a[j]); }\n    return 0;\n}\n')
    yield 'proof-budget', text, 0, (0, '0\n1\n2\n3\n', '')


def stencil_cases():
    """Full-array dyadic reference for a six-sweep ping-pong stencil."""
    # Exact dyadic values avoid floating tolerance or compiler-generated
    # expectations. Reassert each boundary in both ordering variants.
    for name,n,first_tail,changed,delta,unknown,removed in (
        ('stencil-single-interior',3,False,False,0.0,False,1),
        ('stencil-changed-boundary',17,False,True,0.0,False,0),
        ('stencil-tail-first',65,True,True,0.0,False,1),
        ('stencil-runtime-initialization',257,False,False,0.5,True,0),
    ):
        left=-3.0+delta
        right=float((n-1)%7-3)+delta
        if changed:left+=1.0
        init='((i%7)-3) as f64'+(' + delta' if unknown else '')
        stores=[f'a[0]={left:.1f};',f'a[{n-1}]={right:.1f};']
        if first_tail:stores.reverse()
        body=(f'let mut a:[f64;{n}]; let mut b:[f64;{n}];\n'
              f'for i in 0..{n} {{ a[i]={init}; b[i]=0.0; }}\n'
              +' '.join(stores)+
              '\nfor pass in 0..3 { sweep(a,b); sweep(b,a); }\n'
              f'for i in 0..{n} {{ print(a[i]); }}\n')
        sweep=(f'fn sweep(a:[f64;{n}], b:mut [f64;{n}]) {{\n'
               f'  b[0]=a[0]; for i in 1..{n-1} {{ b[i]=(a[i-1]+2.0*a[i]+a[i+1])*0.25; }}'
               f' b[{n-1}]=a[{n-1}];\n}}\n')
        text=sweep+('fn run(delta:f64) {\n'+body+'}\nfn main()->i64 { run(0.5); return 0; }\n'
                    if unknown else 'fn main()->i64 {\n'+body+'return 0;\n}\n')
        values=[float(i%7-3)+delta for i in range(n)]
        values[0]=left;values[-1]=right
        for _ in range(6):
            values=[values[0]]+[(values[i-1]+2.0*values[i]+values[i+1])*0.25 for i in range(1,n-1)]+[values[-1]]
        yield name, text, removed, (0, ''.join(format(v, '.17g')+'\n' for v in values), '')

def cases():
    # A trap must preserve its source position and evaluation order.
    trapping = [
        ('bounds', 'fn note()->i64{print(9);return 1;}',
         base+'for i in 0..4 {a[i]=1.0;} a[4]=note() as f64;',
         'a[4]', 'index 4 outside [0, 4)', ''),
        ('division', '', base+'for i in 0..4 {a[i]=1.0;} a[3]=(1/0) as f64;',
         '1/0', 'invalid i64 division', ''),
        ('rem-overflow', '', base+'for i in 0..4 {a[i]=1.0;} a[3]=((-9223372036854775807-1)%-1) as f64;',
         '%-1', 'invalid i64 division', ''),
    ]
    cases=list(CASES)
    trap_expected = {}
    for name, functions, body, marker, diagnostic, out in trapping:
        text=functions+'\nfn main()->i64 { '+body+' return 0; }\n'
        column=text.splitlines()[1].index(marker)+1
        if name in ('bounds','division'):
            column+=2 if name=='bounds' else 1
        trap_expected[name]=(2,out,f'axiom:2:{column}: {diagnostic}\n')
        cases.append((name,functions,body,0,out))
    for name, functions, body, removed, out in cases:
        text=functions+'\nfn main()->i64 { '+body+' return 0; }\n'
        yield name,text,removed,trap_expected.get(name,(0,out,''))
    yield from boundary_cases()
    yield from stencil_cases()


def check(compiler, reference, folder):
    rows=[]
    graphs=[]
    boundary_names = {case[0] for case in boundary_cases()}
    stencil_names = {case[0] for case in stencil_cases()}
    for name, text, removed, expected_result in cases():
        file = folder / (name+'.ax')
        file.write_text(text)
        before = run([compiler, file, '--dump-ir'], check=True).stdout
        result=run([compiler,file,'--dump-ir','--ir-array-rse'])
        assert result.returncode == 0, (name, result.stderr)
        after=result.stdout
        if name in boundary_names:
            assert before.count('array_store ') == 2, name
        assert before.count('array_store ') - after.count('array_store ') == removed, name
        assert before.count('check_index ') == after.count('check_index '), name
        if name in stencil_names:
            # Value IDs are renumbered after removal. Match source locations
            # and dimensions instead of IDs; keep every original index check.
            def locations(graph, operation):
                return re.findall(r'\b'+operation+r' .*?(@[0-9]+:[0-9]+)$', graph, re.M)
            checks = 'check_index dim=0'
            assert len(locations(before, checks)) == 13, name
            assert locations(before, checks) == locations(after, checks), name
            stores = locations(before, 'array_store')
            assert len(stores) == 7, name
            # Only the first post-initialization boundary store may be removed.
            # The changed boundary and every sweep store must survive.
            wanted = stores[:-2]+stores[-1:] if removed else stores
            assert locations(after, 'array_store') == wanted, name
            if not removed:
                assert before == after, name
            calls = locations(before, 'call_void sweep')
            assert len(calls) == 2 and calls == locations(after, 'call_void sweep'), name
            if reference:
                graphs.append(dict(case=name,source_sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
                                    before=before,after=after,removed=removed))
        routes=[(compiler,[]),(compiler,['--via-ir']),
                (compiler,['--via-ir','--ir-array-rse']),
                (compiler,['--via-ir','--ir-cprop','--ir-dse','--ir-array-rse'])]
        if reference:
            routes.insert(0,(reference,[]))
        for level in ('-O0','-O3'):
            for tool,mode in routes:
                exe=folder/'test'
                run([tool,file,level,*mode,'-o',exe],check=True)
                actual=run([exe])
                observed=actual.returncode,actual.stdout,actual.stderr
                assert observed==expected_result, (name,level,mode,observed,expected_result)
                if reference:
                    rows.append(dict(case=name,source_sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
                          level=level,route='accepted' if tool==reference else str(mode),result=observed,removed=removed))
        print('PASS',name,flush=True)
    # Invalid option combinations fail instead of silently enabling the pass.
    for flags in (['--ir-array-rse'], ['--check','--ir-array-rse'],
                  ['--dump-liveness','--ir-array-rse'],
                  ['--via-ir','--ir-array-rse','--parallel-workers','2'],
                  ['--dump-ir','--ir-array-rse','--ir-array-rse']):
        x=run([compiler,file,*flags])
        assert x.returncode==1 and '--ir-array-rse' in x.stderr, flags
    return rows, graphs

if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler', type=Path)
    parser.add_argument('--reference', type=Path)
    parser.add_argument('--record', type=Path)
    args=parser.parse_args()
    if args.record and (not args.reference or args.record.exists()):
        parser.error('--record needs --reference and a new output file')
    with tempfile.TemporaryDirectory(prefix='axiom-array-rse-') as tmp:
        compiler=args.compiler.resolve()
        reference=args.reference.resolve() if args.reference else None
        rows,graphs=check(compiler,reference,Path(tmp))
    if args.record:
        def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
        def rev(p):
            return subprocess.check_output(['git','-C',p,'rev-parse','HEAD'],text=True).strip()
        accepted=rev(reference.parents[2])
        if accepted!='d0daefdde1502682b19a494c4e697a227745a6b8':
            raise ValueError('incorrect accepted compiler revision')
        data=dict(schema=1,accepted=accepted,base_revision=rev(Path(__file__).resolve().parents[1]),
                  compiler_sha256=sha(compiler),reference_sha256=sha(reference),
                  runtime_sha256=sha(compiler.parent/'libaxiom_rt.a'),
                  test_sha256=sha(Path(__file__)),rows=rows,stencil_graphs=graphs)
        args.record.write_text(json.dumps(data,indent=2)+'\n')
