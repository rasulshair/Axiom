#!/usr/bin/env python3
"""Matched ordered dot products with a different input on each repetition."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from boundary_bench import ACCEPTED, digest, revision, sample
from matvec_bench import CAPTURE, ROUNDS, hyperfine_samples, machine

ROOT = Path(__file__).resolve().parents[1]
CASES = tuple((n, repeats) for middle, repeats in ((8, 65536), (32, 16384), (128, 4096))
              for n in (middle - 1, middle, middle + 1))
CPP = 'bench/cpp/repeated_dot.cpp'
PYTHON = 'bench/python/repeated_dot.py'
COMMON = ['-O3', '-march=native']
GRAPH = [*COMMON, '--via-ir', '--ir-cprop', '--ir-dse']
MODES = {
    'cpp': ['-std=c++20', *COMMON, '-ffp-contract=off'],
    'direct-checked': COMMON,
    'direct-unchecked': [*COMMON, '--unchecked'],
    'graph-checked': GRAPH,
    'graph-unchecked': [*GRAPH, '--unchecked'],
    'graph-slp': [*GRAPH, '--unchecked', '--ir-slp'],
    'graph-none': [*GRAPH, '--unchecked', '--ir-unroll=none'],
    'graph-late': [*GRAPH, '--unchecked', '--ir-unroll=late'],
    'python': [],
    'numpy': [],
}
SOURCES = ('bench/dot_bench.py', 'bench/boundary_bench.py', 'bench/matvec_bench.py', CPP, PYTHON)


def source(n, repeats):
    return f'''fn dot(a:[f64;{n}], b:[f64;{n}])->f64 {{
    let mut sum=0.0;
    for k in 0..{n} {{ sum=sum+a[k]*b[k]; }}
    return sum;
}}
fn main()->i64 {{
    let mut a:[f64;{n}];
    let mut b:[f64;{n}];
    for k in 0..{n} {{
        a[k]=(k%7-3) as f64;
        b[k]=(k%11-5) as f64;
    }}
    let mut total=0.0;
    let start=clock();
    for rep in 0..{repeats} {{
        let index=rep%{n};
        a[index]=a[index]+1.0;
        total=total+dot(a,b);
    }}
    print(clock()-start);
    print(total);
    for k in 0..{n} {{ print(a[k]); }}
    return 0;
}}
'''


def expected(n, repeats):
    # Every update adds b[index] to the dot. Use exact integer arithmetic
    # and a closed-form sum of complete periods plus the tail.
    if type(n) is not int or type(repeats) is not int or n < 1 or repeats < 1:
        raise ValueError('positive integer shape and repetitions required')
    # |a[k]| <= 3 + ceil(repeats / n), |b[k]| <= 5.
    # This bound covers products, partial sums and the accumulated total,
    # even under arbitrary order. Every integer is representable in binary64.
    if 5*n*(3+(repeats+n-1)//n)*repeats >= 2**53:
        raise ValueError('cohort exceeds exact binary64 integer range')
    a = [k % 7 - 3 for k in range(n)]
    b = [k % 11 - 5 for k in range(n)]
    original = sum(x*y for x, y in zip(a, b))
    # Update k occurs at r=k+qn, with weight repeats-r.
    count = [(repeats+n-1-k)//n for k in range(n)]
    total = repeats*original + sum(b[k]*(m*(repeats-k)-n*m*(m-1)//2)
                                   for k,m in enumerate(count))
    final = [x+m for x,m in zip(a,count)]
    return ''.join(f'{x}\n' for x in (total, *final)).encode()


def order(ordinal):
    modes = list(MODES)
    offset = ordinal % len(modes)
    return modes[offset:] + modes[:offset]


def record(compiler, reference, core, output):
    if core not in os.sched_getaffinity(0) or revision(reference.parents[2]) != ACCEPTED:
        raise ValueError('unavailable core or unverified accepted checkout')
    partial = output.with_suffix('.partial.json')
    if output.exists() or partial.exists():
        raise FileExistsError('choose unused output and partial paths')
    data = dict(schema=1, utc=datetime.now(timezone.utc).isoformat(), revision=revision(ROOT),
                accepted=ACCEPTED, compiler_sha256=digest(compiler.read_bytes()),
                reference_sha256=digest(reference.read_bytes()),
                sources={p:digest((ROOT/p).read_bytes()) for p in SOURCES}, host=machine(core),
                capture_source=CAPTURE, capture_sha256=digest(CAPTURE.encode()),
                modes=MODES, rounds=ROUNDS, warmups=1, cases=[])
    with tempfile.TemporaryDirectory(prefix='axiom-dot-') as tmp:
        folder = Path(tmp)
        for ordinal, (n, repeats) in enumerate(CASES):
            ax = folder/'case.ax'
            ax.write_text(source(n, repeats))
            oracle = expected(n, repeats)
            commands, binaries = {}, {}
            for mode, flags in MODES.items():
                binary = folder/mode
                if mode in ('python','numpy'):
                    commands[mode] = [sys.executable, ROOT/PYTHON, mode, n, repeats]
                    continue
                if mode == 'cpp':
                    cmd = ['clang++-18', *flags, f'-DEXTENT={n}', f'-DREPEATS={repeats}', ROOT/CPP]
                else:
                    cmd = [compiler, ax, *flags]
                subprocess.run([*cmd,'-o',binary], check=True, timeout=60)
                commands[mode] = [binary]
                binaries[mode] = digest(binary.read_bytes())
            ref_binary = folder/'accepted'
            subprocess.run([reference, ax, *MODES['direct-unchecked'], '-o', ref_binary],
                           check=True, timeout=60)
            ref = sample([ref_binary], oracle, core)
            ref['binary_sha256'] = digest(ref_binary.read_bytes())
            # Changed binary bytes are not correctness failures; the exact
            # accepted-reference output, however, must match the oracle.
            runs = [hyperfine_samples(folder, mode, commands[mode], oracle, core)
                    for mode in order(ordinal)]
            data['cases'].append(dict(n=n,repeats=repeats,source_sha256=digest(ax.read_bytes()),
                                      expected_sha256=digest(oracle),binaries=binaries,
                                      reference=ref,mode_runs=runs))
            partial.write_text(json.dumps(data,separators=(',',':'))+'\n')
            print(f'PASS dot n={n} repeats={repeats}: {len(runs)*(ROUNDS+1)} full outputs plus accepted',flush=True)
    with output.open('x') as stream:
        json.dump(data,stream,separators=(',',':'));stream.write('\n')
    partial.unlink()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler',type=Path,required=True)
    parser.add_argument('--reference',type=Path,required=True)
    parser.add_argument('--core',type=int,default=min(os.sched_getaffinity(0)))
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    record(args.compiler.resolve(),args.reference.resolve(),args.core,args.output.resolve())
