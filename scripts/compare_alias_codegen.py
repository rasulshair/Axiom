#!/usr/bin/env python3
"""Capture matched LLVM IR, remarks and assembly around the alias proof."""
import argparse
import hashlib
import json
import re
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'bench'))
from run_bench import specialized_source
from compare_graph_alias import FLAGS
from compare_graph_runtime import digest

CASES = [('matmul', 128), ('dot', 1000000), ('saxpy', 1000000), ('stencil', 512)]


def observe(before, after):
    result = dict(compilers=dict(before=digest(before), after=digest(after)), cases=[])
    with TemporaryDirectory() as tmp:
        source = Path(tmp) / 'kernel.ax'
        for kernel, n in CASES:
            source.write_text(specialized_source(kernel, n))
            for setting in ('checked', 'unchecked'):
                flags = FLAGS + ['--no-inline'] + (['--unchecked'] if setting == 'unchecked' else [])
                for mode, compiler in (('before', before), ('after', after)):
                    ir = subprocess.run([compiler, source, *flags, '--remarks', '--emit-llvm'],
                                        check=True, capture_output=True, text=True, timeout=60)
                    asm = subprocess.run([compiler, source, *flags, '--emit-asm'],
                                         check=True, capture_output=True, text=True, timeout=60)
                    # Retain the full hot kernel and full remarks, plus hashes of
                    # the complete module/assembly for independent reproduction.
                    kernel_ir = re.search(r'(?ms)^define [^\n]*@ax\.kernel\([^\n]*\{\n.*?^}', ir.stdout).group()
                    kernel_asm = re.search(r'(?ms)^ax\.kernel:.*?^\s*\.size\s+ax\.kernel,.*?$', asm.stdout).group()
                    result['cases'].append(dict(kernel=kernel, n=n, setting=setting, mode=mode,
                         flags=flags, source_sha256=digest(source), llvm_kernel=kernel_ir,
                         remarks=ir.stderr, assembly_kernel=kernel_asm,
                         ir_sha256=hashlib.sha256(ir.stdout.encode()).hexdigest(),
                         asm_sha256=hashlib.sha256(asm.stdout.encode()).hexdigest(),
                         kernel_ir_sha256=hashlib.sha256(kernel_ir.encode()).hexdigest(),
                         kernel_asm_sha256=hashlib.sha256(kernel_asm.encode()).hexdigest()))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before', type=Path)
    parser.add_argument('after', type=Path)
    args = parser.parse_args()
    print(json.dumps(observe(args.before.resolve(), args.after.resolve()), separators=(',', ':')))
