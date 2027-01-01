"""Compare the inspection-only change against separately built baseline compilers."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
from datetime import datetime,timezone

ROOT=Path(__file__).resolve().parents[1]
LEVELS=('-O0','-O2')
PASSES=((),('--ir-dse',),('--ir-cprop',),('--ir-cprop','--ir-dse'))
SOURCE_FILES=('axiom','include/axiom/parallel.hpp','src/driver/main.cpp','src/ir/parallel.cpp')

def sha(data):
    return hashlib.sha256(data).hexdigest()

def digest(text):
    return sha(text.encode())

def file_hash(path):
    return sha(Path(path).read_bytes())

def cases(root=ROOT):
    text=(root/'examples/inspection/parallel_bound.ax').read_text()
    return (('bound',text,'16\n',''),
            ('alias',text.replace('a[i] = i as f64','a[i] = a[i]'),'0\n',''),
            ('trap',text.replace('upper = 17','upper = 18'),'',
             f"axiom:4:{text.splitlines()[3].index('a[i]')+3}: index 17 outside [0, 17)\n"))

def checked(args):
    p=subprocess.run(args,check=True,capture_output=True,text=True,timeout=60)
    if p.stderr:raise RuntimeError(p.stderr)
    return p.stdout

def execute(compiler,source,exe,flags):
    checked([compiler,source,*flags,'-o',exe])
    p=subprocess.run([exe],capture_output=True,text=True,timeout=30)
    return [p.returncode,p.stdout,p.stderr],file_hash(exe)

def record(reference,previous,candidate,output):
    paths={k:Path(v).resolve() for k,v in [('reference',reference),('previous',previous),('candidate',candidate)]}
    versions={k:checked([p,'--version']).strip() for k,p in paths.items()}
    hashes={k:file_hash(p) for k,p in paths.items()}
    if len(set(hashes.values()))!=3:raise ValueError('expected independently built compiler binaries')
    rows=[];refs=[]
    with tempfile.TemporaryDirectory(prefix='parallel inspect compare ') as work:
        work=Path(work);src=work/'program.ax';exe=work/'native'
        for name,text,answer,error in cases():
            src.write_text(text)
            expected=[2 if error else 0,answer,error]
            for level in LEVELS:
                ref,binary=execute(paths['reference'],src,exe,[level])
                if ref!=expected: raise AssertionError((name,level,ref,expected))
                refs.append(dict(case=name,level=level,result=ref,binary_sha256=binary))
                for passed in PASSES:
                    flags=[level,'--via-ir','--parallel-workers=4',*passed]
                    sides=[]
                    for role in ('previous','candidate'):
                        result,binary=execute(paths[role],src,exe,flags)
                        if result!=expected:raise AssertionError((name,level,passed,role,result,expected))
                        ir=checked([paths[role],src,*flags,'--emit-llvm'])
                        asm=checked([paths[role],src,*flags,'--emit-asm'])
                        sides.append(dict(role=role,result=result,binary_sha256=binary,ir=ir,assembly=asm,
                                          ir_sha256=digest(ir),assembly_sha256=digest(asm)))
                    if any(sides[0][k]!=sides[1][k] for k in ('ir','assembly','binary_sha256')):
                        raise AssertionError((name,level,passed,'native output changed'))
                    rows.append(dict(case=name,source_sha256=digest(text),level=level,flags=flags,observations=sides))
    data=dict(schema=1,utc=datetime.now(timezone.utc).isoformat(),compiler_sha256=hashes,compiler_versions=versions,
              source_sha256={p:file_hash(ROOT/p) for p in SOURCE_FILES},
              generator_sha256=file_hash(Path(__file__)),fixture_sha256=file_hash(ROOT/'examples/inspection/parallel_bound.ax'),
              references=refs,pairs=rows)
    with Path(output).open('xb') as f:f.write(gzip.compress(json.dumps(data,separators=(',',':')).encode(),mtime=0))
    print(f'PASS {len(refs)} accepted reference outputs, {len(rows)} native LLVM/assembly/executable digest pairs')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('reference','previous','candidate','output'):p.add_argument(name,type=Path)
    a=p.parse_args();record(a.reference,a.previous,a.candidate,a.output)
