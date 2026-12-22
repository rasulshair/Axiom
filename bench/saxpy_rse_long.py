#!/usr/bin/env python3
"""Longer in-process repeat control for the existing short SAXPY proof cohort."""
import argparse
from datetime import datetime, timezone
import gzip
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

from boundary_bench import ACCEPTED, THREADS, digest, parse_output, revision
from matvec_bench import machine
from saxpy_padding_study import REPEATS as SHORT, static_counts
from saxpy_rse_timing import CASES, ROUNDS, order
from saxpy_store_study import artifact, mode_flags, run, source

ROOT = Path(__file__).resolve().parents[1]
REPEATS = 1048576
SOURCES = ('bench/saxpy_rse_long.py', 'bench/saxpy_rse_timing.py',
           'bench/saxpy_store_study.py', 'bench/saxpy_padding_study.py',
           'bench/boundary_bench.py', 'bench/matvec_bench.py')


def program(v, a, b):
    original = source(v, a, b)
    before = f'for rep in 0..{SHORT}'
    if original.count(before) != 1:
        raise ValueError('changed repeat loop')
    return original.replace(before, f'for rep in 0..{REPEATS}')


def expected():
    return (''.join(f'{i%5-2+REPEATS*3*(i%7-3)}\n' for i in range(32)) + '0\n').encode()


def observe(exe, core):
    start = time.perf_counter_ns()
    p = subprocess.run(['taskset', '-c', str(core), str(exe)],
                       env=dict(os.environ, **THREADS), capture_output=True, timeout=90)
    wall = time.perf_counter_ns() - start
    if p.returncode or p.stderr:
        raise ValueError('native execution failed')
    elapsed = parse_output(p.stdout, expected())
    return dict(returncode=p.returncode, stdout=p.stdout.decode('ascii'),
                stderr=p.stderr.decode('ascii'), kernel_seconds=elapsed, wall_ns=wall)


def record(compiler, reference, core, output):
    partial = output.with_suffix('.partial.json.gz')
    if output.exists() or partial.exists() or core not in os.sched_getaffinity(0):
        raise ValueError('existing output or unavailable CPU')
    if revision(reference.parents[2]) != ACCEPTED:
        raise ValueError('unverified accepted reference')
    data = dict(schema=1, utc=datetime.now(timezone.utc).isoformat(), revision=revision(ROOT),
                accepted=ACCEPTED, compiler_sha256=digest(compiler.read_bytes()),
                runtime_sha256=digest((compiler.parent/'libaxiom_rt.a').read_bytes()),
                reference_sha256=digest(reference.read_bytes()),
                sources={p:digest((ROOT/p).read_bytes()) for p in SOURCES},
                host=machine(core), repeats=REPEATS, short_repeats=SHORT,
                rounds=ROUNDS, warmups=1, cases=[], observations=[])
    with tempfile.TemporaryDirectory(prefix='axiom-rse-long-') as tmp:
        folder = Path(tmp)
        src = folder/'case.ax'
        binaries = {}
        for v, a, b in CASES:
            src.write_text(program(v, a, b))
            ref = folder/'reference'
            ref_flags = mode_flags(v, 'direct')
            run([reference, src, *ref_flags, '-o', ref])
            ref_result = observe(ref, core)
            row = dict(variant=v, a_store=a, b_store=b,
                       source_sha256=digest(src.read_bytes()),
                       reference=dict(binary_sha256=digest(ref.read_bytes()), flags=ref_flags,
                                      **ref_result), modes=[])
            for enabled in (False, True):
                flags = [*mode_flags(v, 'slp'), *(['--ir-array-rse'] if enabled else [])]
                target = folder/f'{v}-{int(a)}-{int(b)}-{int(enabled)}'
                llvm = run([compiler, src, *flags, '--emit-llvm'])
                asm = run([compiler, src, *flags, '--emit-asm'])
                if llvm.stderr or asm.stderr:
                    raise ValueError('inspection diagnostic')
                run([compiler, src, *flags, '-o', target])
                row['modes'].append(dict(enabled=enabled, flags=flags,
                                         binary_sha256=digest(target.read_bytes()),
                                         llvm=artifact(llvm.stdout), asm=artifact(asm.stdout),
                                         counts=static_counts(llvm.stdout.decode(), asm.stdout.decode())))
                binaries[v, a, b, enabled] = target
            data['cases'].append(row)
        for r in range(-1, ROUNDS):
            for i, (v, a, b, enabled) in enumerate(order(r)):
                data['observations'].append(dict(round=r, position=i, variant=v,
                    a_store=a, b_store=b, enabled=enabled,
                    **observe(binaries[v, a, b, enabled], core)))
            print(f'PASS round {r}: {len(binaries)} full outputs', flush=True)
            partial.write_bytes(gzip.compress((json.dumps(data,separators=(',',':'))+'\n').encode(),mtime=0))
    output.write_bytes(partial.read_bytes())
    partial.unlink()


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compiler', type=Path, required=True)
    p.add_argument('--reference', type=Path, required=True)
    p.add_argument('--core', type=int, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    record(a.compiler.resolve(), a.reference.resolve(), a.core, a.output.resolve())
