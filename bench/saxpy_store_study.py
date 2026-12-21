#!/usr/bin/env python3
"""Diagnose SLP sensitivity to redundant element initialization stores."""
import argparse
from datetime import datetime, timezone
import gzip
import itertools
import json
from pathlib import Path
import subprocess
import tempfile

from boundary_bench import ACCEPTED, digest, parse_output, revision
from saxpy_padding_study import VARIANTS, source as padded_source, expected as padded_expected, flags, static_counts

ROOT = Path(__file__).resolve().parents[1]
STORES = tuple(itertools.product((False, True), repeat=2))
MODES = ('direct', 'graph', 'slp', 'late', 'slp-late')
SOURCES = ('bench/saxpy_store_study.py', 'bench/saxpy_padding_study.py', 'bench/boundary_bench.py')


def source(variant, a_store, b_store):
    raw = padded_source('active', variant)
    # Natural length-32 initialization makes a[31] == bias and b[31] == -1.
    # Therefore the optional overwrites below have identical values, with
    # known in-bounds local storage. This is a source control, not a compiler
    # rewrite or equivalence claim for arbitrary programs.
    raw = raw.replace('for i in 0..31 {\n        a[i]', 'for i in 0..32 {\n        a[i]')
    raw = raw.replace('for i in 0..31 { print(b[i]); }\n    print(b[31]);',
                      'for i in 0..32 { print(b[i]); }')
    raw = raw.replace('    b[31] = 12345.0;\n', '    b[31] = -1.0;\n')
    if not a_store:
        raw = raw.replace('    a[31] = bias as f64;\n', '')
    if not b_store:
        raw = raw.replace('    b[31] = -1.0;\n', '')
    return raw


def expected():
    return padded_expected().replace(b'12345\n0\n', b'-1\n0\n')


def mode_flags(variant, mode):
    if mode in ('late','slp-late'):
        return [*flags('active',variant,'slp' if mode=='slp-late' else 'graph'),
                '--ir-unroll=late']
    return flags('active',variant,mode)


def run(command):
    return subprocess.run(command, capture_output=True, check=True, timeout=90)


def artifact(body):
    return dict(text=body.decode(),sha256=digest(body))


def record(compiler, reference, output):
    if output.exists() or revision(reference.parents[2]) != ACCEPTED:
        raise ValueError('existing output or incorrect accepted compiler')
    rows=[]
    with tempfile.TemporaryDirectory(prefix='axiom-redundant-store-') as tmp:
        folder=Path(tmp)
        path=folder/'case.ax'
        for variant in VARIANTS:
            for a_store,b_store in STORES:
                program=source(variant,a_store,b_store)
                path.write_text(program)
                oracle=expected()
                ref=folder/'accepted'
                run([reference,path,*flags('active',variant,'direct'),'-o',ref])
                ref_run=run([ref])
                if ref_run.stderr:
                    raise ValueError('accepted compiler output diagnostic')
                parse_output(ref_run.stdout,oracle)
                graph=run([compiler,path,'--dump-ir'])
                scalar=run([compiler,path,'--dump-ir','--ir-cprop','--ir-dse'])
                raw_llvm=run([compiler,path,'-O0','--via-ir','--ir-cprop','--ir-dse','--emit-llvm'])
                for result in (graph,scalar,raw_llvm):
                    if result.stderr:
                        raise ValueError('unexpected inspection diagnostic')
                row=dict(variant=variant,a_store=a_store,b_store=b_store,
                         source_sha256=digest(program.encode()),reference_sha256=digest(ref.read_bytes()),
                         reference_output=artifact(ref_run.stdout),graph=artifact(graph.stdout),
                         scalar_passes=artifact(scalar.stdout),llvm_o0=artifact(raw_llvm.stdout),modes=[])
                for mode in MODES:
                    opts=mode_flags(variant,mode)
                    base=[compiler,path,*opts]
                    ir=run([*base,'--remarks','--emit-llvm'])
                    asm=run([*base,'--emit-asm'])
                    plain=run([*base,'--emit-llvm'])
                    if ir.stdout!=plain.stdout or plain.stderr or asm.stderr:
                        raise ValueError('remarks changed code or unexpected diagnostic')
                    native=folder/'native'
                    run([*base,'-o',native])
                    result=run([native])
                    if result.stderr:
                        raise ValueError('native output diagnostic')
                    parse_output(result.stdout,oracle)
                    row['modes'].append(dict(mode=mode,flags=opts,binary_sha256=digest(native.read_bytes()),
                        llvm=artifact(ir.stdout),asm=artifact(asm.stdout),remarks=artifact(ir.stderr),
                        output=artifact(result.stdout),counts=static_counts(ir.stdout.decode(),asm.stdout.decode())))
                rows.append(row)
                print(f'PASS {variant} a_store={a_store} b_store={b_store}: accepted + all five current native routes full oracle',flush=True)
    data=dict(schema=1,utc=datetime.now(timezone.utc).isoformat(),revision=revision(ROOT),
              compiler_revision=revision(compiler.parents[2]),accepted=ACCEPTED,
              compiler_sha256=digest(compiler.read_bytes()),reference_sha256=digest(reference.read_bytes()),
              runtime_sha256=digest((compiler.parent/'libaxiom_rt.a').read_bytes()),
              sources={p:digest((ROOT/p).read_bytes()) for p in SOURCES},rows=rows)
    output.write_bytes(gzip.compress((json.dumps(data,separators=(',',':'))+'\n').encode(),mtime=0))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--compiler',required=True,type=Path)
    p.add_argument('--reference',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    a=p.parse_args()
    record(a.compiler.resolve(),a.reference.resolve(),a.output.resolve())
