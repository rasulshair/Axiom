"""Matched checked one-dimensional stencil RSE timing protocol.

Run --verify-only while builds are concurrent. Timing requires explicit idle
confirmation after inspecting the host; no results from this draft are a
release claim or a new comparable benchmark case.
"""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'bench'))
from boundary_bench import THREADS
from matvec_bench import machine

ROUNDS=10


def digest(data):
    return hashlib.sha256(data).hexdigest()


def oracle(n,unknown):
    v=[2*(i%7-3)+int(unknown) for i in range(n)]
    v[0]+=2
    for _ in range(6):
        v=[4*v[0]]+[v[i-1]+2*v[i]+v[i+1] for i in range(1,n-1)]+[4*v[-1]]
    return ''.join(f'{x}\n' for x in v).encode()


def validate_output(result,expected):
    if result.returncode or result.stderr:
        raise ValueError('failed stencil execution')
    elapsed,body=result.stdout.split(b'\n',1)
    seconds=float(elapsed)
    if not math.isfinite(seconds) or seconds<0 or body!=expected:
        raise ValueError('invalid timer or full-array output')
    return seconds


def order(cases,round_id):
    # Adjacent pairs, rotated case order, equal order exposure across
    # ten measured rounds; the warmup is not included in statistics.
    offset=(round_id+1)%len(cases)
    for case in cases[offset:]+cases[:offset]:
        for enabled in ((False,True) if (round_id+cases.index(case))%2==0 else (True,False)):
            yield case,enabled


def record(compiler,shape,core,output,verify_only):
    if core not in os.sched_getaffinity(0):
        raise ValueError('unavailable CPU')
    if not verify_only and (output is None or output.exists() or output.with_suffix('.partial.json.gz').exists()):
        raise ValueError('choose an unused output and partial path')
    evidence=json.loads(shape.read_text())
    if digest(compiler.read_bytes())!=evidence['compiler_sha256'] or digest(
            (compiler.parent/'libaxiom_rt.a').read_bytes())!=evidence['runtime_sha256']:
        raise ValueError('compiler/runtime differ from preflight, regenerate shape evidence')
    cases=[r['case'] for r in evidence['rows']]
    if len(cases)!=len(set(cases)) or not cases:
        raise ValueError('invalid case identities')
    data=dict(schema=1,utc=datetime.now(timezone.utc).isoformat(),
              base_revision=subprocess.check_output(['git','-C',ROOT,'rev-parse','HEAD'],text=True).strip(),
              compiler_sha256=evidence['compiler_sha256'],runtime_sha256=evidence['runtime_sha256'],
              shape_sha256=digest(shape.read_bytes()),host=machine(core),rounds=ROUNDS,warmups=1,
              cases=[],observations=[])
    with tempfile.TemporaryDirectory(prefix='axiom-stencil-matched-') as tmp:
        work=Path(tmp)
        binaries={}
        expected={}
        for row in evidence['rows']:
            name=row['case']
            expected[name]=oracle(row['n'],row['unknown'])
            if digest(expected[name])!=row['expected_sha256'] or digest(row['source'].encode())!=row['source_sha256']:
                raise ValueError('source/oracle provenance')
            source=work/(name+'.ax')
            source.write_text(row['source'])
            case=dict(case=name,source_sha256=row['source_sha256'],expected_sha256=row['expected_sha256'],
                      n=row['n'],unknown=row['unknown'],modes=[])
            for enabled in (False,True):
                flags=['-O3','--via-ir']+(['--ir-array-rse'] if enabled else [])
                exe=work/'native'
                result=subprocess.run([compiler,source.name,*flags,'-o',exe],cwd=work,
                                      check=True,capture_output=True,timeout=90)
                if result.stderr:
                    raise ValueError('unexpected compile diagnostic')
                own=digest(exe.read_bytes())
                mode='graph-on' if enabled else 'graph-off'
                expected_hash=next(m['binary_sha256'] for m in row['native'] if m['mode']==mode)
                if own!=expected_hash:
                    raise ValueError('recompiled binary does not match exact preflight shape')
                saved=work/f'{name}-{int(enabled)}'
                shutil.copy2(exe,saved)
                binaries[name,enabled]=saved
                case['modes'].append(dict(enabled=enabled,flags=flags,binary_sha256=own))
            data['cases'].append(case)
        if verify_only:
            for name,enabled in order(cases,-1):
                result=subprocess.run(['taskset','-c',str(core),binaries[name,enabled]],
                                      env=dict(os.environ,**THREADS),capture_output=True,timeout=90)
                validate_output(result,expected[name])
                print('PASS exact binary and complete oracle',name,enabled,flush=True)
            print('Compile/output preflight only; no timing observations recorded.')
            return
        # The explicit idle confirmation belongs to the operator. Do not
        # schedule this alongside builds, tests, fuzzing or other measurements.
        partial=output.with_suffix('.partial.json.gz')
        for round_id in range(-1,ROUNDS):
            for pos,(name,enabled) in enumerate(order(cases,round_id)):
                start=time.perf_counter_ns()
                result=subprocess.run(['taskset','-c',str(core),binaries[name,enabled]],
                                      env=dict(os.environ,**THREADS),capture_output=True,timeout=90)
                wall=time.perf_counter_ns()-start
                elapsed=validate_output(result,expected[name])
                data['observations'].append(dict(round=round_id,position=pos,case=name,enabled=enabled,
                    returncode=result.returncode,stdout=result.stdout.decode(),stderr=result.stderr.decode(),
                    initialization_plus_sweeps_seconds=elapsed,wall_ns=wall))
            partial.write_bytes(gzip.compress((json.dumps(data,separators=(',',':'))+'\n').encode(),mtime=0))
            print('PASS complete paired round',round_id,flush=True)
        output.write_bytes(partial.read_bytes())
        partial.unlink()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler',type=Path,required=True)
    parser.add_argument('--shape',type=Path,required=True)
    parser.add_argument('--core',type=int,required=True)
    parser.add_argument('--output',type=Path)
    parser.add_argument('--verify-only',action='store_true')
    parser.add_argument('--idle-confirmed',action='store_true')
    args=parser.parse_args()
    if not args.verify_only and not args.idle_confirmed:
        parser.error('timing requires a verified idle host; use --verify-only otherwise')
    record(args.compiler.resolve(),args.shape.resolve(),args.core,args.output,args.verify_only)
