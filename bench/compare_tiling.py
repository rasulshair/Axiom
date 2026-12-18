#!/usr/bin/env python3
"""Generate and compare an explicitly tiled matrix kernel, not a compiler pass."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import struct
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
DIRECT = ['-O3', '-march=native', '--no-inline']
GRAPH = [*DIRECT, '--via-ir', '--ir-cprop', '--ir-dse']
MODES = {
    'direct-checked': DIRECT,
    'direct-unchecked': [*DIRECT, '--unchecked'],
    'graph-checked': GRAPH,
    'graph-unchecked': [*GRAPH, '--unchecked'],
}
CPP_FLAGS = ['-std=c++20', '-O3', '-march=native', '-ffp-contract=off']
CASES = ((128, 16), (128, 32), (130, 32), (256, 32), (259, 32), (512, 32), (515, 64))
SAMPLES = 8


def generate(n, tile, pattern, tiled):
    if not 1 <= n <= 1024 or not 1 <= tile <= 1024 or pattern not in ('ordinary', 'cancellation'):
        raise ValueError('extent and tile must be 1..1024; choose ordinary or cancellation data')
    shape = f'[f64; {n},{n}]'
    if tiled:
        blocks = (n+tile-1)//tile
        # Explicitly clamp every tile. Each output element still gets its k
        # contributions in increasing order, even at partial tile boundaries.
        loops = f'''    for ib in 0..{blocks} {{
        let ilo = ib*{tile};
        let mut ihi = ilo+{tile};
        if ihi > {n} {{ ihi = {n}; }}
        for kb in 0..{blocks} {{
            let klo = kb*{tile};
            let mut khi = klo+{tile};
            if khi > {n} {{ khi = {n}; }}
            for jb in 0..{blocks} {{
                let jlo = jb*{tile};
                let mut jhi = jlo+{tile};
                if jhi > {n} {{ jhi = {n}; }}
                for i in ilo..ihi {{
                    for k in klo..khi {{
                        let x = a[i,k];
                        for j in jlo..jhi {{ c[i,j] = c[i,j] + x*b[k,j]; }}
                    }}
                }}
            }}
        }}
    }}'''
    else:
        loops = f'''    for i in 0..{n} {{
        for k in 0..{n} {{
            let x = a[i,k];
            for j in 0..{n} {{ c[i,j] = c[i,j] + x*b[k,j]; }}
        }}
    }}'''
    if pattern == 'ordinary':
        init = f'''            let offset = i*{n}+j;
            a[i,j] = (offset%7) as f64;
            b[i,j] = (offset%5) as f64;
            c[i,j] = 0.0;'''
    else:
        init = '''            if j%4 == 0 { a[i,j] = 1.0e20; }
            else if j%4 == 2 { a[i,j] = -1.0e20; }
            else { a[i,j] = 1.0; }
            if i%2 == 1 { a[i,j] = -a[i,j]; }
            b[i,j] = (j%3-1) as f64;
            c[i,j] = 3.0;'''
    return f'''// Explicit {'tiled' if tiled else 'untiled'} i-k-j matrix multiplication.
// Only called with disjoint local arrays; no alias or reassociation assumption.
fn kernel(a: {shape}, b: {shape}, c: mut {shape}) {{
{loops}
}}
fn main() -> i64 {{
    let mut a: {shape};
    let mut b: {shape};
    let mut c: {shape};
    for i in 0..{n} {{
        for j in 0..{n} {{
{init}
        }}
    }}
    let start = clock();
    kernel(a,b,c);
    print(clock()-start);
    // Print every element OUTSIDE the kernel timer, not just a checksum.
    for i in 0..{n} {{
        for j in 0..{n} {{ print(c[i,j]); }}
    }}
    return 0;
}}
'''


def output_digest(values):
    # Hash IEEE binary64 values (including sign of zero), independent of text
    # formatting. The reference and every measured execution are parsed.
    return hashlib.sha256(struct.pack(f'>{len(values)}d', *values)).hexdigest()


def decode_output(text, n, wall_ns):
    lines = text.splitlines()
    if len(lines) != n*n+1:
        raise ValueError('incomplete or extra matrix output')
    elapsed, *values = map(float, lines)
    if (not math.isfinite(elapsed) or elapsed < 0 or
            wall_ns is not None and not 0 < elapsed <= wall_ns/1e9 or
            not all(math.isfinite(v) for v in values)):
        raise ValueError('nonfinite output or invalid kernel duration')
    return elapsed, values


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def emit(record):
    print(json.dumps(record, separators=(',', ':'), allow_nan=False), flush=True)


def measure(compiler, core):
    os.chdir(ROOT)
    if core not in os.sched_getaffinity(0):
        raise ValueError('requested CPU is not available')
    os.sched_setaffinity(0, {core})
    revision = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    # The caller must build this exact clean compiler/runtime revision.
    subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--', 'src', 'include', 'runtime'], check=True)
    info = dict(line.split(':', 1) for line in Path('/proc/cpuinfo').read_text().split('\n\n')[0].splitlines() if ':' in line)
    info = {k.strip(): v.strip() for k, v in info.items()}
    oracle_source = ROOT / 'bench/cpp/matmul_oracle.cpp'
    emit(dict(kind='header', schema=1, revision=revision, compiler_sha256=digest(compiler),
              generator_sha256=digest(Path(__file__)), oracle_sha256=digest(oracle_source),
              compiler_version=subprocess.check_output([compiler, '--version'], text=True).strip(),
              cxx_version=subprocess.check_output(['clang++-18', '--version'], text=True).splitlines()[0],
              oracle_flags=CPP_FLAGS, flags=MODES, cases=CASES, samples=SAMPLES,
              host=dict(cpu=info['model name'], flags=info['flags'].split(), core=core,
                        os=platform.platform(), ram=Path('/proc/meminfo').read_text().splitlines()[0]),
              utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())))
    with tempfile.TemporaryDirectory(prefix='axiom-tiling-') as tmp:
        work = Path(tmp)
        oracle = work / 'oracle'
        subprocess.run(['clang++-18', *CPP_FLAGS, oracle_source, '-o', oracle], check=True, timeout=90)
        modes = [(route, tiled) for route in MODES for tiled in (False, True)]
        for n, tile in CASES:
            expected = subprocess.run([oracle, str(n), 'ordinary'], check=True, capture_output=True, text=True, timeout=180)
            values = list(map(float, expected.stdout.splitlines()))
            if expected.stderr or len(values) != n*n or not all(map(math.isfinite, values)):
                raise ValueError('bad C++ oracle result')
            want = output_digest(values)
            emit(dict(kind='case', n=n, tile=tile, output_sha256=want, elements=len(values),
                      oracle_binary_sha256=digest(oracle)))
            binaries, hashes = {}, {}
            for tiled in (False, True):
                source = work / f'{tiled}.ax'
                source.write_text(generate(n, tile, 'ordinary', tiled))
                for route, flags in MODES.items():
                    binary = work / f'{route}-{tiled}'
                    subprocess.run([compiler, source, *flags, '-o', binary], check=True, timeout=180)
                    binaries[route, tiled] = binary
                    hashes[route, tiled] = (digest(source), digest(binary))
            for round_no in range(-1, SAMPLES):
                rotation = max(round_no, 0)
                for position, (route, tiled) in enumerate(modes[rotation:] + modes[:rotation]):
                    binary = binaries[route, tiled]
                    start = time.perf_counter_ns()
                    result = subprocess.run([binary], check=True, capture_output=True, text=True, timeout=180)
                    wall = time.perf_counter_ns()-start
                    if result.stderr:
                        raise ValueError(result.stderr)
                    elapsed, actual = decode_output(result.stdout, n, wall)
                    observed = output_digest(actual)
                    if observed != want:
                        raise ValueError(f'wrong result {n=}/{tile=}/{route=}/{tiled=}')
                    source_hash, binary_hash = hashes[route, tiled]
                    emit(dict(kind='sample', n=n, tile=tile, route=route, tiled=tiled,
                              round=round_no, position=position, source_sha256=source_hash,
                              binary_sha256=binary_hash, output_sha256=observed,
                              kernel_seconds=elapsed, wall_ns=wall))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    source = commands.add_parser('source', help='print editable Axiom program')
    source.add_argument('--extent', type=int, required=True)
    source.add_argument('--tile', type=int, required=True)
    source.add_argument('--pattern', choices=('ordinary', 'cancellation'), default='ordinary')
    source.add_argument('--tiled', action='store_true')
    run = commands.add_parser('measure', help='run the paired matrix experiment')
    run.add_argument('compiler', type=Path)
    run.add_argument('--core', type=int, default=min(os.sched_getaffinity(0)))
    args = parser.parse_args()
    if args.command == 'source':
        print(generate(args.extent, args.tile, args.pattern, args.tiled), end='')
    else:
        measure(args.compiler.resolve(), args.core)
