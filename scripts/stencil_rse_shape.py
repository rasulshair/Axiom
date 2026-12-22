#!/usr/bin/env python3
"""Record matched LLVM IR for the independent one-dimensional stencil controls."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
from ir_array_rse import stencil_cases


def float_store_sites(ir):
    return len(re.findall(r'(?m)^\s+store (?:double|<\d+ x double>)(?=\s)',ir))


def digest(data):
    return hashlib.sha256(data).hexdigest()


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    if args.output.exists():
        parser.error('choose a new output path')
    compiler=args.compiler.resolve()
    rows=[]
    with tempfile.TemporaryDirectory(prefix='axiom-stencil-llvm-') as t:
        work=Path(t)
        for name,text,removed,_ in stencil_cases():
            file=work/(name+'.ax')
            file.write_text(text)
            for level in ('-O0','-O3'):
                modes=[]
                for enabled in (False,True):
                    command=[compiler,file.name,level,'--via-ir','--emit-llvm']
                    if enabled:
                        command.append('--ir-array-rse')
                    result=subprocess.run(command,cwd=work,check=True,capture_output=True,timeout=45)
                    if result.stderr or not result.stdout:
                        raise ValueError('unexpected LLVM stream result')
                    ir=result.stdout.decode()
                    modes.append(dict(enabled=enabled,llvm=ir,llvm_sha256=digest(result.stdout),
                                      float_store_sites=float_store_sites(ir)))
                same=modes[0]['llvm']==modes[1]['llvm']
                rows.append(dict(case=name,source_sha256=digest(text.encode()),level=level,
                                 graph_removed=removed,identical_llvm=same,modes=modes))
                print(name,level,modes[0]['float_store_sites'],modes[1]['float_store_sites'],
                      'identical',same,flush=True)
    record=dict(schema=1,compiler_sha256=digest(compiler.read_bytes()),
                test_sha256=digest((ROOT/'tests/ir_array_rse.py').read_bytes()),
                base_revision=subprocess.check_output(['git','-C',ROOT,'rev-parse','HEAD'],
                                                     text=True).strip(),rows=rows)
    args.output.write_bytes(gzip.compress((json.dumps(record,indent=2)+'\n').encode(),mtime=0))
    print(len(rows),'matched LLVM IR pairs; no timing measurement')


if __name__=='__main__':
    main()
