"""Generate compact independent local-array proof/counterexample programs."""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import random
import subprocess
import tempfile

SEEDS=(17,31,67,113,211,359)
CLASSES=('full','subrange','outside','empty','different','clobbered',
         'runtime-zero','runtime-nonzero')

def generator(seed):
    rng=random.Random(seed)
    functions=[]
    main=[]
    full_output=[]
    removal={}
    for j,kind in enumerate(CLASSES):
        n=rng.randrange(4,13)
        lo,hi=(0,n) if kind=='full' else (rng.randrange(0,n-2),rng.randrange(n-1,n+1))
        if kind=='empty':
            lo=hi=rng.randrange(0,n+1)
        if kind=='outside':
            lo=1;hi=n-1
        idx=(0 if kind=='outside' else
             rng.randrange(lo,hi) if lo<hi else rng.randrange(n))
        second=rng.randrange(lo,hi) if lo<hi else rng.randrange(n)
        mod=rng.randrange(2,8)
        scale=rng.choice((-3,-2,1,2,3))
        bias=rng.randrange(-8,9)
        if kind=='runtime-zero':
            idx=0
            lo=0
            hi=max(1,hi)
        if kind=='runtime-nonzero':
            lo=0;hi=n;idx=1
        runtime=kind.startswith('runtime')
        base='bias' if runtime else str(bias)
        offset=(idx%mod)*scale
        # Negative scale is a valid source operation; the restricted proof
        # does not currently evaluate integer unary negation inside a loop.
        # Use a subtraction of nonnegative magnitude to cover it explicitly.
        expression=(f'0-(i%{mod})*{abs(scale)}' if scale<0 else f'(i%{mod})*{scale}')
        # Negative source literal is a unary negation; constant bias is
        # spelled as an exact subtraction in the loop expression.
        constant_bias=f'(0-{abs(bias)})' if bias<0 else str(bias)
        rhs=f'{offset+bias}.0' if not runtime else ('bias as f64' if offset==0 else f'(bias+{offset}) as f64')
        value=offset+bias
        if kind=='different':
            value+=11
            rhs=f'{value}.0'
        arr=[123]*n
        brr=[456]*n
        for i in range(lo,hi):
            arr[i]=(i%mod)*scale+bias
            brr[i]=i+3
        extra=''
        if kind=='clobbered':
            extra=f'a[{idx}]={arr[idx]+17}.0;'
            arr[idx]+=17
        arr[idx]=value
        brr[second]=second+3
        # The spelling 0-negative may be a graph subtraction, giving
        # exact checked integer evaluation. Runtime integer snapshots are
        # proven only under zero identities at the selected iteration.
        a_removed=int(lo<=idx<hi and kind not in ('different','clobbered')
                      and (not runtime or offset==0))
        b_removed=int(lo<=second<hi)
        name=f'case_{j}'
        removal[name]=a_removed+b_removed
        functions.append(f'''fn {name}({('bias:i64' if runtime else '')}) {{
    let mut a:[f64;{n}];
    let mut b:[f64;{n}];
    for i in 0..{n} {{ a[i]=123.0; b[i]=456.0; }}
    for i in {lo}..{hi} {{
        a[i]=(({expression})+{base if runtime else constant_bias}) as f64;
        b[i]=(i+3) as f64;
    }}
    {extra} a[{idx}]={rhs}; b[{second}]={second+3}.0;
    for i in 0..{n} {{ print(a[i]); print(b[i]); }}
}}''')
        main.append(f'{name}({bias if runtime else ""});')
        full_output.extend(str(x) for pair in zip(arr,brr) for x in pair)
    return '\n'.join(functions)+'\nfn main()->i64 {'+''.join(main)+'return 0;}\n', '\n'.join(full_output)+'\n',removal


def split_graph(text):
    functions={}
    for line in text.splitlines():
        if line.startswith('fn '):
            name=line.split()[1]
            functions[name]=[0,0]
        elif 'array_store ' in line:
            functions[name][0]+=1
        elif 'check_index ' in line:
            functions[name][1]+=1
    return functions


def run(args):
    return subprocess.run([str(a) for a in args],capture_output=True,text=True,check=True,timeout=90)


def check(compiler,reference,folder):
    rows=[]
    for seed in SEEDS:
        text,want,removals=generator(seed)
        src=folder/f'generated-{seed}.ax'
        src.write_text(text)
        raw=run([compiler,src,'--dump-ir'])
        optimized=run([compiler,src,'--dump-ir','--ir-array-rse'])
        assert not raw.stderr and not optimized.stderr
        before=split_graph(raw.stdout)
        after=split_graph(optimized.stdout)
        row=dict(seed=seed,source_sha256=hashlib.sha256(text.encode()).hexdigest(),original_graph=raw.stdout,
                 optimized_graph=optimized.stdout,results=[])
        for name,count in removals.items():
            assert before[name][0]-after[name][0]==count,(seed,name,before[name],after[name],count)
            assert before[name][1]==after[name][1],(seed,name,'lost index check')
        tools=[(compiler,[]),(compiler,['--via-ir']),(compiler,['--via-ir','--ir-array-rse']),
               (compiler,['--via-ir','--ir-cprop','--ir-dse','--ir-array-rse'])]
        if reference:
            tools.insert(0,(reference,[]))
        for level in ('-O0','-O3'):
            for tool,flags in tools:
                exe=folder/'test'
                run([tool,src,level,*flags,'-o',exe])
                observed=run([exe])
                assert observed.stdout==want and not observed.stderr,(seed,level,flags)
                if reference:
                    row['results'].append(dict(level=level,route='accepted' if tool==reference else str(flags),
                                               returncode=observed.returncode,stdout=observed.stdout,stderr=observed.stderr))
        rows.append(row)
        print('PASS',seed,'eight independent loop and mutation classes, all full outputs',flush=True)
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('compiler',type=Path)
    p.add_argument('--reference',type=Path)
    p.add_argument('--record',type=Path)
    a=p.parse_args()
    if a.record and (not a.reference or a.record.exists()):
        p.error('--record needs --reference and a new output file')
    with tempfile.TemporaryDirectory(prefix='axiom-rse-generated-') as tmp:
        compiler=a.compiler.resolve()
        reference=a.reference.resolve() if a.reference else None
        rows=check(compiler,reference,Path(tmp))
    if a.record:
        def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()
        accepted=subprocess.check_output(['git','-C',reference.parents[2],'rev-parse','HEAD'],text=True).strip()
        if accepted!='d0daefdde1502682b19a494c4e697a227745a6b8':
            raise ValueError('incorrect accepted compiler')
        data=dict(schema=1,utc=datetime.now(timezone.utc).isoformat(),accepted=accepted,
                  base_revision=subprocess.check_output(['git','-C',Path(__file__).resolve().parents[1],'rev-parse','HEAD'],text=True).strip(),
                  compiler_sha256=digest(compiler),
                  reference_sha256=digest(reference),runtime_sha256=digest(compiler.parent/'libaxiom_rt.a'),
                  source_sha256=digest(Path(__file__)),rows=rows)
        a.record.write_bytes(gzip.compress((json.dumps(data,separators=(',',':'))+'\n').encode(),mtime=0))
