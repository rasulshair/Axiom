#!/usr/bin/env python3
"""Verify explicit AVX2 and optimization remarks with the serial cleanup policy."""
import argparse
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'bench'))
from boundary_bench import digest, parse_output
from saxpy_runtime_control import source, expected


def verify(compiler):
    count=0
    with TemporaryDirectory(prefix='axiom-clean-target-') as tmp:
        folder=Path(tmp)
        src,binary=folder/'case.ax',folder/'native'
        for n in (31,32,33,8193):
            src.write_text(source(n,3,'runtime'))
            for level in ('-O2','-O3'):
                for safety in ([],['--unchecked']):
                    flags=[level,'-mavx2','--via-ir','--ir-cprop','--ir-dse',
                           '--ir-slp','--ir-unroll=late-clean',*safety]
                    def run(*args):
                        return subprocess.run([compiler,src,*flags,*args],capture_output=True,
                                              timeout=60,check=True)
                    ir=run('--emit-llvm')
                    asm=run('--emit-asm')
                    remarked=run('--emit-llvm','--remarks')
                    assert not ir.stderr and not asm.stderr and remarked.stdout==ir.stdout
                    assert not re.search(rb'%zmm[0-9]+|%k[0-7]\b',asm.stdout), (n,flags)
                    # TargetMachine flags need not appear as function IR attributes.
                    # Verify actual emitted vector widths and instructions, not an assumed metadata spelling.
                    if n==32:
                        assert b'<4 x double>' in ir.stdout and b'%ymm' in asm.stdout,(n,flags)
                    build=run('-o',binary)
                    assert not build.stderr and not build.stdout
                    result=subprocess.run([binary],capture_output=True,check=True,timeout=30)
                    assert not result.stderr
                    parse_output(result.stdout,expected(n,3))
                    count+=1
                    # The output time varies; digest the independent numerical suffix.
                    print(f'PASS {n=} {level} {"unchecked" if safety else "checked"} '
                          f'IR={digest(ir.stdout)} asm={digest(asm.stdout)} '
                          f'output={digest(result.stdout.partition(bytes([10]))[2])}')
    print(f'PASS {count} explicit AVX2 target and LLVM remarks comparisons')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('compiler',type=Path)
    args=p.parse_args()
    verify(args.compiler.resolve())
