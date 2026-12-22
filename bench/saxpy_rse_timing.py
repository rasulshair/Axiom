#!/usr/bin/env python3
"""Paired timing control on the exact flag-off/on SAXPY cohort."""
import argparse
from datetime import datetime, timezone
import gzip
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

from boundary_bench import THREADS, digest, parse_output, revision
from matvec_bench import machine
from saxpy_store_study import VARIANTS, STORES, expected, mode_flags, run, source

ROOT=Path(__file__).resolve().parents[1]
ROUNDS=10
CASES=tuple((v,a,b) for v in VARIANTS for a,b in STORES)
SOURCES=('bench/saxpy_rse_timing.py','bench/saxpy_store_study.py',
         'bench/saxpy_padding_study.py','bench/boundary_bench.py','bench/matvec_bench.py')


def order(round_id):
    # Keep off/on observations adjacent and balance which executes first.
    # Move the pair around each round rather than running each case in a batch.
    offset=(round_id+1)*3 % len(CASES)
    rotated=CASES[offset:]+CASES[:offset]
    for case in rotated:
        for enabled in ((False,True) if (round_id+CASES.index(case))%2==0 else (True,False)):
            yield (*case,enabled)


def observe(exe, core):
    start=time.perf_counter_ns()
    result=subprocess.run(['taskset','-c',str(core),str(exe)],env=dict(os.environ,**THREADS),
                          capture_output=True,timeout=90)
    wall=time.perf_counter_ns()-start
    if result.returncode or result.stderr:
        raise ValueError('failed array RSE timed execution')
    elapsed=parse_output(result.stdout,expected())
    return dict(returncode=result.returncode,stdout=result.stdout.decode('ascii'),
                stderr=result.stderr.decode('ascii'),kernel_seconds=elapsed,wall_ns=wall)


def record(compiler, shape, core, output):
    partial=output.with_suffix('.partial.json.gz')
    if output.exists() or partial.exists() or core not in os.sched_getaffinity(0):
        raise ValueError('existing output or unavailable CPU')
    evidence=json.loads(gzip.decompress(shape.read_bytes()))
    if (digest(compiler.read_bytes())!=evidence['compiler_sha256'] or
        digest((compiler.parent/'libaxiom_rt.a').read_bytes())!=evidence['runtime_sha256']):
        raise ValueError('compiler or runtime does not match shape record')
    history={(r['variant'],r['a_store'],r['b_store']):r for r in evidence['rows']}
    data=dict(schema=1,utc=datetime.now(timezone.utc).isoformat(),revision=revision(ROOT),
              compiler_sha256=evidence['compiler_sha256'],runtime_sha256=evidence['runtime_sha256'],
              shape_sha256=digest(shape.read_bytes()),
              sources={p:digest((ROOT/p).read_bytes()) for p in SOURCES},
              host=machine(core),rounds=ROUNDS,warmups=1,cases=[],observations=[])
    with tempfile.TemporaryDirectory(prefix='axiom-rse-timing-') as tmp:
        folder=Path(tmp)
        binaries={}
        for v,a,b in CASES:
            case=folder/'case.ax'
            case.write_text(source(v,a,b))
            row=dict(variant=v,a_store=a,b_store=b,source_sha256=digest(case.read_bytes()),modes=[])
            for enabled in (False,True):
                opts=[*mode_flags(v,'slp'),*(['--ir-array-rse'] if enabled else [])]
                exe=folder/f'{v}-{int(a)}-{int(b)}-{int(enabled)}'
                run([compiler,case,*opts,'-o',exe])
                own=digest(exe.read_bytes())
                prior=next(m for m in history[v,a,b]['modes'] if m['enabled']==enabled)
                if own!=prior['binary_sha256']:
                    raise ValueError('timed binary does not match shape record')
                row['modes'].append(dict(enabled=enabled,binary_sha256=own,flags=opts))
                binaries[v,a,b,enabled]=exe
            data['cases'].append(row)
        for round_id in range(-1,ROUNDS):
            for position,key in enumerate(order(round_id)):
                v,a,b,enabled=key
                data['observations'].append(dict(round=round_id,position=position,variant=v,
                    a_store=a,b_store=b,enabled=enabled,**observe(binaries[key],core)))
            print(f'PASS round {round_id}: {len(binaries)} complete numerical outputs',flush=True)
            partial.write_bytes(gzip.compress((json.dumps(data,separators=(',',':'))+'\n').encode(),mtime=0))
    output.write_bytes(partial.read_bytes())
    partial.unlink()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compiler',type=Path,required=True)
    p.add_argument('--shape',type=Path,required=True)
    p.add_argument('--core',type=int,required=True)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    record(args.compiler.resolve(),args.shape.resolve(),args.core,args.output.resolve())
