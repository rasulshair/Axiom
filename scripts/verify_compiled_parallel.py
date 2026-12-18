#!/usr/bin/env python3
"""Instrument actual emitted LLVM callbacks and run them with Clang TSan."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from datetime import datetime,timezone

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from parallel_codegen import program

CASES=((257,2,0),(8193,4,0),(8193,4,3),(8193,8,3))
SOURCES=('src/irgen/lower.cpp','src/ir/parallel.cpp','src/driver/main.cpp',
         'src/backend/backend.cpp','include/axiom/backend.hpp',
         'runtime/axiom_rt.c','runtime/axiom_parallel.c','runtime/axiom_parallel.h',
         'tests/parallel_codegen.py','scripts/verify_compiled_parallel.py')
FLAGS=['-O1','-fsanitize=thread','-g']
RUNTIME=['runtime/axiom_rt.c','runtime/axiom_parallel.c']


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def run(args,env=None):
    p=subprocess.run(args,capture_output=True,timeout=120,check=True,env=env)
    if p.stderr: raise RuntimeError(p.stderr.decode(errors='replace'))
    return p.stdout


def callback(ir):
    # Isolate the actual outlined function body, not declarations or caller.
    lines=ir.splitlines()
    starts=[i for i,line in enumerate(lines) if line.startswith('define ') and '@ax.parallel.k.' in line]
    if len(starts)!=1: raise ValueError('missing unique outlined callback')
    start=starts[0]
    end=lines.index('}',start+1)
    body='\n'.join(lines[start:end+1])+'\n'
    if not re.search(r'call void @__tsan_read\d+',body) or not re.search(r'call void @__tsan_write\d+',body):
        raise ValueError('callback memory access was not TSan-instrumented')
    return body


def verify(compiler,out):
    os.chdir(ROOT)
    records=[]
    header=dict(kind='header',schema=1,utc=datetime.now(timezone.utc).isoformat(),
                revision=run(['git','rev-parse','HEAD']).decode().strip(),
                compiler_sha256=digest(compiler.read_bytes()),compiler_version=run([str(compiler),'--version']).decode().strip(),
                clang=run(['clang-18','--version']).decode().splitlines()[0],
                flags=FLAGS,settings={'TSAN_OPTIONS':'halt_on_error=1'},
                cases=[list(c) for c in CASES],source_hashes={p:digest(Path(p).read_bytes()) for p in SOURCES})
    with tempfile.TemporaryDirectory(prefix='axiom-codegen-race-') as tmp:
        tmp=Path(tmp)
        for n,w,level in CASES:
            src=tmp/'case.ax';src.write_text(program(n))
            raw=run([str(compiler),str(src),'--via-ir','--parallel-workers',str(w),f'-O{level}','--emit-llvm'])
            text=raw.decode()
            marked,count=re.subn(r'(?m)^(define [^\n]*?) \{$',r'\1 sanitize_thread {',text)
            if not count or count!=sum(line.startswith('define ') for line in text.splitlines()):
                raise ValueError('not all emitted function definitions instrumentable')
            ir=tmp/'marked.ll';ir.write_text(marked)
            instrumented=tmp/'instrumented.ll'
            run(['clang-18','-S','-emit-llvm',*FLAGS,str(ir),'-o',str(instrumented)])
            instrumentation=instrumented.read_text()
            body=callback(instrumentation)
            exe=tmp/'race'
            run(['clang-18',*FLAGS,str(ir),*RUNTIME,'-pthread','-lm','-o',str(exe)])
            output=run([str(exe)],env=dict(os.environ,TSAN_OPTIONS='halt_on_error=1'))
            expected=''.join(f'{i%7+2*(i%5)}\n' for i in range(n)).encode()
            if output!=expected:raise ValueError('wrong instrumented native output')
            records.append(dict(kind='case',n=n,workers=w,level=level,source_sha256=digest(src.read_bytes()),
                raw_ir_sha256=digest(raw),marked_ir_sha256=digest(ir.read_bytes()),
                instrumented_ir_sha256=digest(instrumented.read_bytes()),callback_ir=body,
                callback_sha256=digest(body.encode()),binary_sha256=digest(exe.read_bytes()),
                output_sha256=digest(output),output=output.decode(),returncode=0,stderr=''))
    out.mkdir(parents=True,exist_ok=False)
    (out/'header.json').write_text(json.dumps(header,indent=2)+'\n')
    for row in records:
        (out/f"{row['n']}-{row['workers']}-o{row['level']}.json").write_text(json.dumps(row,indent=2)+'\n')
    print(f'PASS {len(records)} actual instrumented native callback cases, every output verified')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('compiler',type=Path)
    p.add_argument('out',type=Path)
    a=p.parse_args()
    verify(a.compiler.resolve(),a.out.resolve())
