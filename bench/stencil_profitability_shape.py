"""Correctness and code-shape preflight for a future matched stencil timing study.

Do not interpret the clock field as a measurement: builds and verification
are concurrent. It is parsed only to check the planned output protocol.
"""
import argparse
from pathlib import Path
import hashlib
import json
import math
import re
import subprocess
import tempfile

ROOT=Path(__file__).resolve().parents[1]
SEED_CASES=(('tail65',65,False,1),('heap8193',8193,False,1),
            ('runtime257',257,True,0))


def source(name,n,unknown):
    init='((i%7)-3) as f64'+(' + delta' if unknown else '')
    right=float((n-1)%7-3)+(0.5 if unknown else 0.0)
    left=-3.0+(0.5 if unknown else 0.0)+1.0
    head=f'''fn sweep(a:[f64;{n}], b:mut [f64;{n}]) {{
    b[0]=a[0];
    for i in 1..{n-1} {{ b[i]=(a[i-1]+2.0*a[i]+a[i+1])*0.25; }}
    b[{n-1}]=a[{n-1}];
}}
'''
    body=f'''    let mut a:[f64;{n}];
    let mut b:[f64;{n}];
    let start=clock();
    for i in 0..{n} {{ a[i]={init}; b[i]=0.0; }}
    a[{n-1}]={right:.1f};
    a[0]={left:.1f};
    for pass in 0..3 {{ sweep(a,b); sweep(b,a); }}
    print(clock()-start);
    for i in 0..{n} {{ print(a[i]*8192.0); }}
'''
    return head+('fn run(delta:f64) {\n'+body+'}\nfn main()->i64 { run(0.5); return 0; }\n'
                 if unknown else 'fn main()->i64 {\n'+body+'    return 0;\n}\n')


def oracle(n,unknown):
    # Numerators at denominator 2, then exactly multiply denominator by
    # four after each sweep. All values stay far inside binary64 exact
    # integer range; no floating point tolerance or compiler oracle.
    v=[2*(i%7-3)+int(unknown) for i in range(n)]
    v[0]+=2
    for _ in range(6):
        v=[4*v[0]]+[v[i-1]+2*v[i]+v[i+1] for i in range(1,n-1)]+[4*v[-1]]
    return ''.join(f'{x}\n' for x in v).encode()


def digest(data): return hashlib.sha256(data).hexdigest()

def run(args,work):
    return subprocess.run(args,cwd=work,check=True,capture_output=True,timeout=90)


def store_sites(llvm):
    return len(re.findall(r'(?m)^\s+store (?:double|<\d+ x double>)(?=\s)',llvm))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler',type=Path,required=True)
    parser.add_argument('--reference',type=Path,required=True)
    parser.add_argument('--reference-root',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    COMPILER=args.compiler.resolve()
    REFERENCE=args.reference.resolve()
    if subprocess.check_output(['git','-C',args.reference_root,'rev-parse','HEAD'],text=True).strip()!='d0daefdde1502682b19a494c4e697a227745a6b8':
        parser.error('reference must use the accepted revision')
    if args.output.exists():
        parser.error('choose an unused output path')
    rows=[]
    with tempfile.TemporaryDirectory(prefix='axiom-stencil-profitability-preflight-') as t:
        work=Path(t)
        for name,n,unknown,removed in SEED_CASES:
            file=work/(name+'.ax')
            program=source(name,n,unknown)
            file.write_text(program)
            expected=oracle(n,unknown)
            before=run([COMPILER,file.name,'--dump-ir'],work)
            after=run([COMPILER,file.name,'--dump-ir','--ir-array-rse'],work)
            assert not before.stderr and not after.stderr
            assert before.stdout.count(b'array_store ')-after.stdout.count(b'array_store ')==removed
            assert before.stdout.count(b'check_index ')==after.stdout.count(b'check_index ')
            outputs=[]
            for mode,tool,flags in (('accepted',REFERENCE,[]),('direct',COMPILER,[]),
                                    ('graph-off',COMPILER,['--via-ir']),
                                    ('graph-on',COMPILER,['--via-ir','--ir-array-rse'])):
                exe=work/'native'
                run([tool,file.name,'-O3',*flags,'-o',exe],work)
                observed=run([exe],work)
                elapsed,body=observed.stdout.split(b'\n',1)
                assert not observed.stderr and math.isfinite(float(elapsed)) and float(elapsed)>=0
                assert body==expected,(name,mode)
                outputs.append(dict(mode=mode,output_sha256=digest(body),
                                    binary_sha256=digest(exe.read_bytes()),cells=len(body.splitlines()),
                                    timer_field_valid=True))
            llvm=[]
            for enabled in (False,True):
                opts=['--ir-array-rse'] if enabled else []
                result=run([COMPILER,file.name,'-O3','--via-ir','--emit-llvm',*opts],work)
                assert not result.stderr
                llvm.append(dict(enabled=enabled,sha256=digest(result.stdout),
                                 stores=store_sites(result.stdout.decode()),text=result.stdout.decode()))
            rows.append(dict(case=name,n=n,unknown=unknown,source=program,source_sha256=digest(program.encode()),
                             expected_sha256=digest(expected),graph_removed=removed,native=outputs,
                             identical_llvm=llvm[0]['sha256']==llvm[1]['sha256'],llvm=llvm))
            print(name,n,'four native oracles passed; graph removed',removed,
                  'O3 stores',llvm[0]['stores'],llvm[1]['stores'],
                  'IR identical',llvm[0]['sha256']==llvm[1]['sha256'],flush=True)
    data=dict(schema=1,verified_base=subprocess.check_output(['git','-C',ROOT,'rev-parse','HEAD'],text=True).strip(),
              accepted=subprocess.check_output(['git','-C',args.reference_root,'rev-parse','HEAD'],text=True).strip(),
              compiler_sha256=digest(COMPILER.read_bytes()),reference_sha256=digest(REFERENCE.read_bytes()),
              runtime_sha256=digest((COMPILER.parent/'libaxiom_rt.a').read_bytes()),rows=rows)
    args.output.write_text(json.dumps(data,indent=2)+'\n')
    print('12 full native-output comparisons; timer fields validated but no timing values retained')


if __name__=='__main__':
    main()
