#!/usr/bin/env python3
"""Investigate keeping the full j loop when cache-blocking i and k."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time

from compare_tiling import (ROOT, GRAPH, CPP_FLAGS, generate, decode_output,
                            digest, output_digest, emit)

CASES = ((128, 32), (259, 32), (515, 64))
VARIANTS = ('untiled', 'three-axis', 'row-k')
ROUTES = {'graph-checked': GRAPH, 'graph-unchecked': [*GRAPH, '--unchecked']}
SAMPLES = len(VARIANTS)*len(ROUTES)


def row_source(n, tile, pattern, variant):
    if variant not in VARIANTS:
        raise ValueError('unknown tile variant')
    if variant != 'row-k':
        return generate(n, tile, pattern, variant == 'three-axis')
    text = generate(n, tile, pattern, False)
    start = text.index(f'    for i in 0..{n} {{')
    end = text.index('\n}\nfn main()', start)
    blocks = (n+tile-1)//tile
    body = f'''    for ib in 0..{blocks} {{
        let ilo = ib*{tile};
        let mut ihi = ilo+{tile};
        if ihi > {n} {{ ihi = {n}; }}
        for kb in 0..{blocks} {{
            let klo = kb*{tile};
            let mut khi = klo+{tile};
            if khi > {n} {{ khi = {n}; }}
            for i in ilo..ihi {{
                for k in klo..khi {{
                    let x = a[i,k];
                    for j in 0..{n} {{ c[i,j] = c[i,j] + x*b[k,j]; }}
                }}
            }}
        }}
    }}'''
    return text[:start].replace('Explicit untiled', 'Explicit row/k-blocked')+body+text[end:]


def kernel_text(ir, assembly):
    match = re.search(r'(?ms)^define [^\n]*@ax\.kernel\([^\n]*\{\n.*?^}', ir)
    body = re.search(r'(?ms)^ax\.kernel:.*?^\s*\.size\s+ax\.kernel,.*?$', assembly)
    if not match or not body:
        raise ValueError('missing non-inlined hot kernel')
    return match.group(), body.group()


def inspect(compiler, source, flags):
    ir = subprocess.run([compiler, source, *flags, '--emit-llvm', '--remarks'],
                        check=True, text=True, capture_output=True, timeout=90)
    asm = subprocess.run([compiler, source, *flags, '--emit-asm'],
                         check=True, text=True, capture_output=True, timeout=90)
    if asm.stderr:
        raise ValueError(asm.stderr)
    kernel, assembly = kernel_text(ir.stdout, asm.stdout)
    return dict(ir=kernel, assembly=assembly, remarks=ir.stderr,
                ir_sha256=hashlib.sha256(kernel.encode()).hexdigest(),
                asm_sha256=hashlib.sha256(assembly.encode()).hexdigest())


def measure(compiler, core):
    os.chdir(ROOT)
    if core not in os.sched_getaffinity(0):
        raise ValueError('unavailable CPU')
    os.sched_setaffinity(0, {core})
    rev = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--', 'src', 'include', 'runtime'], check=True)
    oracle_source = ROOT / 'bench/cpp/matmul_oracle.cpp'
    info = dict(row.split(':', 1) for row in Path('/proc/cpuinfo').read_text().split('\n\n')[0].splitlines() if ':' in row)
    info = {k.strip(): v.strip() for k, v in info.items()}
    emit(dict(kind='header', schema=1, revision=rev, compiler_sha256=digest(compiler),
              compiler_version=subprocess.check_output([compiler, '--version'], text=True).strip(),
              cxx_version=subprocess.check_output(['clang++-18', '--version'], text=True).splitlines()[0],
              generator_sha256=digest(Path(__file__)), base_generator_sha256=digest(ROOT/'bench/compare_tiling.py'),
              oracle_sha256=digest(oracle_source), oracle_flags=CPP_FLAGS, flags=ROUTES,
              cases=CASES, variants=VARIANTS, samples=SAMPLES, utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
              host=dict(cpu=info['model name'], flags=info['flags'].split(), core=core,
                        os=os.uname().release, ram=Path('/proc/meminfo').read_text().splitlines()[0])))
    with tempfile.TemporaryDirectory(prefix='axiom-row-blocks-') as td:
        work = Path(td)
        oracle = work/'oracle'
        subprocess.run(['clang++-18', *CPP_FLAGS, oracle_source, '-o', oracle], check=True, timeout=90)
        modes = [(route, variant) for route in ROUTES for variant in VARIANTS]
        for n, tile in CASES:
            expected = subprocess.run([oracle, str(n), 'ordinary'], check=True, capture_output=True, text=True, timeout=180)
            vals = list(map(float, expected.stdout.splitlines()))
            if expected.stderr or len(vals) != n*n or not all(map(math.isfinite, vals)):
                raise ValueError('invalid C++ oracle output')
            want = output_digest(vals)
            emit(dict(kind='case', n=n, tile=tile, output_sha256=want, elements=n*n, oracle_binary_sha256=digest(oracle)))
            binaries, hashes = {}, {}
            for variant in VARIANTS:
                source = work/f'{variant}.ax'
                source.write_text(row_source(n, tile, 'ordinary', variant))
                for route, flags in ROUTES.items():
                    binary = work/f'{route}-{variant}'
                    subprocess.run([compiler, source, *flags, '-o', binary], check=True, timeout=180)
                    binaries[route, variant] = binary
                    hashes[route, variant] = (digest(source), digest(binary))
                    emit(dict(kind='codegen', n=n, tile=tile, route=route, variant=variant,
                              source_sha256=digest(source), **inspect(compiler, source, flags)))
            for round_no in range(-1, SAMPLES):
                rotation = max(round_no, 0)
                for position, (route, variant) in enumerate(modes[rotation:]+modes[:rotation]):
                    binary = binaries[route, variant]
                    start = time.perf_counter_ns()
                    result = subprocess.run([binary], check=True, capture_output=True, text=True, timeout=180)
                    wall = time.perf_counter_ns()-start
                    if result.stderr:
                        raise ValueError(result.stderr)
                    elapsed, values = decode_output(result.stdout, n, wall)
                    observed = output_digest(values)
                    if observed != want:
                        raise ValueError(f'wrong result {n=}/{tile=}/{route=}/{variant=}')
                    source_hash, binary_hash = hashes[route, variant]
                    emit(dict(kind='sample', n=n, tile=tile, route=route, variant=variant,
                              round=round_no, position=position, source_sha256=source_hash,
                              binary_sha256=binary_hash, output_sha256=observed,
                              kernel_seconds=elapsed, wall_ns=wall))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('compiler', type=Path)
    p.add_argument('--core', type=int, default=min(os.sched_getaffinity(0)))
    a = p.parse_args()
    measure(a.compiler.resolve(), a.core)
