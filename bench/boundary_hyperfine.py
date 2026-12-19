#!/usr/bin/env python3
"""Re-measure the existing repeated SAXPY cohort using the full Hyperfine protocol."""
import argparse
from datetime import datetime,timezone
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from boundary_bench import (ACCEPTED,CASES,CPP,MODES,PYTHON,ROOT,
                            digest,expected,revision,sample,source)
from matvec_bench import CAPTURE,ROUNDS,hyperfine_samples,machine

HISTORICAL_SOURCES=('bench/boundary_bench.py',CPP,PYTHON,'bench/matvec_bench.py')


def order(ordinal):
    modes=list(MODES);offset=ordinal%len(modes)
    return modes[offset:]+modes[:offset]


def record(compiler,reference,core,output):
    if core not in os.sched_getaffinity(0) or revision(reference.parents[2])!=ACCEPTED:
        raise ValueError('unavailable CPU or unverified accepted checkout')
    if output.exists():
        raise FileExistsError(output)
    partial=output.with_suffix('.partial.json')
    if partial.exists():
        raise FileExistsError(partial)
    data=dict(schema=1,utc=datetime.now(timezone.utc).isoformat(),revision=revision(ROOT),
              accepted=ACCEPTED,compiler_sha256=digest(compiler.read_bytes()),
              reference_sha256=digest(reference.read_bytes()),
              sources={p:digest((ROOT/p).read_bytes()) for p in HISTORICAL_SOURCES},
              runner_sha256=digest(Path(__file__).read_bytes()),host=machine(core),
              capture_source=CAPTURE,capture_sha256=digest(CAPTURE.encode()),
              modes=MODES,rounds=ROUNDS,warmups=1,cases=[])
    with tempfile.TemporaryDirectory(prefix='axiom-boundary-hyperfine-') as tmp:
        folder=Path(tmp)
        for ordinal,(n,repeats) in enumerate(CASES):
            ax=folder/'case.ax';ax.write_text(source(n,repeats));oracle=expected(n,repeats)
            commands={};binaries={}
            for mode,flags in MODES.items():
                binary=folder/mode
                if mode=='cpp':
                    subprocess.run(['clang++-18',*flags,f'-DEXTENT={n}',f'-DREPEATS={repeats}',
                                    ROOT/CPP,'-o',binary],check=True)
                elif mode in ('python','numpy'):
                    commands[mode]=[sys.executable,ROOT/PYTHON,mode,n,repeats]
                    continue
                else:
                    subprocess.run([compiler,ax,*flags,'-o',binary],check=True)
                commands[mode]=[binary];binaries[mode]=digest(binary.read_bytes())
            ref_binary=folder/'accepted'
            subprocess.run([reference,ax,*MODES['direct-unchecked'],'-o',ref_binary],check=True)
            ref=sample([ref_binary],oracle,core);ref['binary_sha256']=digest(ref_binary.read_bytes())
            if ref['binary_sha256']!=binaries['direct-unchecked']:
                raise ValueError('direct accepted binary digest changed')
            runs=[hyperfine_samples(folder,mode,commands[mode],oracle,core) for mode in order(ordinal)]
            data['cases'].append(dict(n=n,repeats=repeats,source_sha256=digest(ax.read_bytes()),
                                      expected_sha256=digest(oracle),binaries=binaries,reference=ref,mode_runs=runs))
            partial.write_text(json.dumps(data,separators=(',',':'))+'\n')
            print(f'PASS {n=} {repeats=}: {len(runs)*(ROUNDS+1)} full outputs plus accepted',flush=True)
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
