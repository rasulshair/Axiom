"""Recursive frame ownership, worker reuse, alias refusal and checked trap ordering."""
import argparse
import gzip
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from parallel_o2_composed import ROUTES, record_base, checked, digest, file_hash

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ('tests/parallel_float_composed.py', 'tests/parallel_o2_composed.py',
           'tests/parallel_recursive.py')
CASES=(('stack',17,3),('heap',8193,3),('tail',33,4),('alias',33,3),('trap',17,3),('empty',33,0))
LEVELS=('-O2','-O3')

def program(kind,n,depth):
    array=f'[f64;{n}]'
    pre=('  first(local,local);\n' if kind=='alias' else '')
    trap=(f'    if d==1{{print(99);print(temp[{n}]);}}\n' if kind=='trap' else '')
    src=f'''fn first(a:{array}, b:mut {array}) {{
  for i in 0..{n}{{b[i]=a[i]+2.0;}}
}}
fn second(a:{array}, b:mut {array}) {{
  for i in 0..{n}{{b[i]=a[i]*3.0;}}
}}
fn visit(d:i64,out:mut {array}) {{
  if d>0 {{
    let mut local:{array}; let mut temp:{array};
    for i in 0..{n}{{local[i]=(i%7+d*11) as f64;}}
{pre}    first(local,temp);
    print(d); print(temp[0]);
{trap}    visit(d-1,out);
    print(out[{n-1}]);
    second(temp,out);
    for i in 0..{n}{{print(out[i]);}}
  }}
}}
fn main()->i64 {{
  let mut result:{array};
  visit({depth},result);
  print(result[0]); print(result[{n-1}]);
  return 0;
}}
'''
    result=[0]*n; values=[]; error=''
    def visit(d):
        nonlocal result,error
        if d==0:return
        temp=[i%7+d*11+(4 if kind=='alias' else 2) for i in range(n)]
        values.extend((d,temp[0]))
        if kind=='trap' and d==1:
            values.append(99)
            line,column=next((i+1,line.index(f'temp[{n}]')+6) for i,line in enumerate(src.splitlines()) if f'print(temp[{n}])' in line)
            error=f'axiom:{line}:{column}: index {n} outside [0, {n})\n'
            return
        visit(d-1)
        if error:return
        values.append(result[-1])
        result=[x*3 for x in temp]
        values.extend(result)
    visit(depth)
    if not error:values.extend((result[0],result[-1]))
    return src,''.join(f'{n}\n' for n in values),error


def flags(opt, mode):
    return [opt, *ROUTES[mode][1:]]


def callback_names(kind, mode):
    if mode != 'parallel-all' or kind == 'empty':
        return []
    return ['second'] if kind == 'alias' else ['first','second']


def inspect_ir(ir, kind, mode):
    if 'define ' not in ir:
        raise ValueError('recursive IR lacks definitions')
    names = sorted(set(re.findall(r'^define [^\n]*@ax\.parallel\.([^.(]+)\.', ir, re.M)))
    targets = [re.search(r'@ax\.parallel\.([^.(]+)\.',line) for line in ir.splitlines()
               if 'call ' in line and '@ax_team_run(' in line]
    expected = callback_names(kind,mode)
    if names != expected or any(target is None for target in targets) or sorted({target[1] for target in targets}) != expected:
        raise ValueError('recursive callback legality or dispatch target mismatch')
    if mode != 'parallel-all' and any('@ax_team_'+name+'(' in ir for name in ('create','run','destroy')):
        raise ValueError('serial recursive route contains team operations')


def pass_line(kind, n, depth, source, answer, error):
    return f'PASS recursive {kind}-{n}-{depth}: {digest(source)} {digest(answer)} {digest(error)}'


def run(compiler, reference=None):
    rows = []
    modes = tuple(mode for mode in ROUTES if reference or mode != 'reference-direct')
    with tempfile.TemporaryDirectory(prefix='axiom recursive dispatch ') as directory:
        folder = Path(directory)
        for kind,n,depth in CASES:
            source,answer,error = program(kind,n,depth)
            src=folder/'recursion.ax'; src.write_text(source)
            name=f'{kind}-{n}-{depth}'
            for opt in LEVELS:
                for mode in modes:
                    binary=reference if mode=='reference-direct' else compiler
                    exe=folder/'native'
                    cmd=[binary,src,*flags(opt,mode)]
                    if checked([*cmd,'-o',exe]):
                        raise ValueError(f'{name}/{opt}/{mode}: compiler stdout')
                    result=subprocess.run([exe],capture_output=True,text=True,timeout=30)
                    if (result.returncode,result.stdout,result.stderr)!=(2 if error else 0,answer,error):
                        raise ValueError(f'{name}/{opt}/{mode}: exact recursive native oracle mismatch')
                    ir=checked([*cmd,'--emit-llvm'])
                    inspect_ir(ir,kind,mode)
                    rows.append(dict(name=name,kind=kind,n=n,depth=depth,opt=opt,mode=mode,
                                     flags=flags(opt,mode),source_sha256=digest(source),
                                     result=[result.returncode,result.stdout,result.stderr],
                                     raw_ir=ir,ir_sha256=digest(ir),binary_sha256=file_hash(exe)))
                    exe.unlink()
            print(pass_line(kind,n,depth,source,answer,error),flush=True)
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('compiler',type=Path)
    p.add_argument('--reference',type=Path)
    p.add_argument('--provenance',type=Path)
    p.add_argument('--record',type=Path)
    a=p.parse_args()
    compiler=a.compiler.resolve()
    reference=a.reference.resolve() if a.reference else None
    if a.record:
        if not reference or not a.provenance or a.record.exists():
            p.error('record requires independently installed reference, provenance and new output')
        sys.path.insert(0,str(ROOT/'scripts'))
        from parallel_recursive_evidence import validate
        from parallel_o2_composed_evidence import validate_provenance
        record=record_base(compiler,reference,json.loads(a.provenance.read_text()),SOURCES)
        validate_provenance(record,ROOT,SOURCES)
        record['rows']=run(compiler,reference)
        validate(record)
        with a.record.open('xb') as stream:
            stream.write(gzip.compress((json.dumps(record,separators=(',',':'))+'\n').encode(),mtime=0))
    else:
        if a.provenance:
            p.error('--provenance requires --record')
        run(compiler,reference)


if __name__=='__main__':
    main()
