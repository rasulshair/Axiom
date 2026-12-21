#!/usr/bin/env python3
"""Match the prior redundant-store cohort and compare explicit array RSE off/on."""
import argparse
from datetime import datetime,timezone
import gzip
import json
from pathlib import Path
import tempfile

from boundary_bench import digest, parse_output, revision
from saxpy_padding_study import static_counts
from saxpy_store_study import VARIANTS, STORES, artifact, expected, mode_flags, run, source

ROOT=Path(__file__).resolve().parents[1]
SOURCES=('bench/saxpy_rse_study.py','bench/saxpy_store_study.py',
         'bench/saxpy_padding_study.py','bench/boundary_bench.py')


def record(compiler, previous, output):
    if output.exists():
        raise ValueError('use a new output path')
    history=json.loads(gzip.decompress(previous.read_bytes()))
    inventory={(r['variant'],r['a_store'],r['b_store']):r for r in history['rows']}
    rows=[]
    with tempfile.TemporaryDirectory(prefix='axiom-saxpy-rse-') as tmp:
        case=Path(tmp)/'case.ax'
        exe=Path(tmp)/'native'
        for variant in VARIANTS:
            for a,b in STORES:
                case.write_text(source(variant,a,b))
                prior=inventory[variant,a,b]
                prior_slp=next(r for r in prior['modes'] if r['mode']=='slp')
                row=dict(variant=variant,a_store=a,b_store=b,source_sha256=digest(case.read_bytes()),modes=[])
                for enabled in (False,True):
                    switch=['--ir-array-rse'] if enabled else []
                    graph=run([compiler,case,'--dump-ir',*switch])
                    ir=run([compiler,case,*mode_flags(variant,'slp'),*switch,'--remarks','--emit-llvm'])
                    asm=run([compiler,case,*mode_flags(variant,'slp'),*switch,'--emit-asm'])
                    plain=run([compiler,case,*mode_flags(variant,'slp'),*switch,'--emit-llvm'])
                    if ir.stdout!=plain.stdout or graph.stderr or asm.stderr or plain.stderr:
                        raise ValueError('unexpected diagnostics or remarks changed emitted IR')
                    run([compiler,case,*mode_flags(variant,'slp'),*switch,'-o',exe])
                    native=run([exe])
                    if native.stderr:
                        raise ValueError('unexpected native diagnostic')
                    parse_output(native.stdout,expected())
                    binary=digest(exe.read_bytes())
                    if not enabled and binary!=prior_slp['binary_sha256']:
                        raise ValueError('flag-off native binary differs from prior matched cohort')
                    row['modes'].append(dict(enabled=enabled,binary_sha256=binary,
                        graph=artifact(graph.stdout),llvm=artifact(ir.stdout),asm=artifact(asm.stdout),
                        output=artifact(native.stdout),remarks=artifact(ir.stderr),
                        counts=static_counts(ir.stdout.decode(),asm.stdout.decode())))
                rows.append(row)
                print('PASS',variant,a,b,'matched flag-off binary; both numerical oracles',flush=True)
    data=dict(schema=1,utc=datetime.now(timezone.utc).isoformat(),base_revision=revision(ROOT),
              compiler_sha256=digest(compiler.read_bytes()),
              runtime_sha256=digest((compiler.parent/'libaxiom_rt.a').read_bytes()),
              prior_sha256=digest(previous.read_bytes()),
              sources={p:digest((ROOT/p).read_bytes()) for p in SOURCES},rows=rows)
    output.write_bytes(gzip.compress((json.dumps(data,separators=(',',':'))+'\n').encode(),mtime=0))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compiler',type=Path,required=True)
    p.add_argument('--previous',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    record(a.compiler.resolve(),a.previous.resolve(),a.output.resolve())
