#!/usr/bin/env python3
"""Instrument the eligible O2 callbacks and measure normal and partial-setup fallback."""
import argparse
import gzip
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from verify_parallel_schedule import (ROOT, mark as single_mark, callback as single_callback,
                                      TSAN_FLAGS, LINK_FLAGS, SETTINGS, MODES, RUNTIME, WRAPPER, SOURCES)
from verify_parallel_multi_dispatch_race import (mark as multi_mark, callback as multi_callback,
                                                marker as multi_marker, DISPATCH_WRAPPER)
from parallel_o2_composed import ROUTES, SOURCES as NATIVE_SOURCES, cases, record_base, checked, digest, file_hash

FLAGS = ROUTES['parallel-all']
SOURCES = tuple(dict.fromkeys((*NATIVE_SOURCES, *SOURCES, 'scripts/verify_parallel_multi_dispatch_race.py',
                              DISPATCH_WRAPPER, 'scripts/verify_parallel_composed_race.py',
                              'tests/parallel_codegen.py', 'scripts/verify_parallel_o2_race.py')))
ARCHIVE = 'parallel-o2-race.json.gz'
MULTI_LINK_FLAGS = [*LINK_FLAGS, '-Wl,--wrap=ax_team_run']


def eligible_cases():
    return {name:(src, output, multi, n) for name,src,output,error,eligible,multi,n in cases()
            if eligible and not error}


def marker(n, multi, mode):
    return multi_marker(n, mode) if multi else MODES[mode]


def mark(raw, multi):
    return multi_mark(raw) if multi else single_mark(raw)


def callback(ir, multi):
    return multi_callback(ir) if multi else single_callback(ir)


def verify(compiler, reference, provenance, output):
    if output.exists():
        raise FileExistsError(output)
    from parallel_o2_race_evidence import validate
    from parallel_o2_composed_evidence import validate_provenance
    record = record_base(compiler, reference, json.loads(provenance.read_text()), SOURCES)
    record.update(clang=checked(['clang-18','--version']).splitlines()[0],
                  flags=FLAGS, tsan_flags=TSAN_FLAGS, link_flags=LINK_FLAGS,
                  multi_link_flags=MULTI_LINK_FLAGS, settings=SETTINGS, cases=[])
    validate_provenance(record, ROOT, SOURCES)
    with tempfile.TemporaryDirectory(prefix='axiom-o2-tsan-') as directory:
        work = Path(directory)
        for name,(source,answer,multi,n) in eligible_cases().items():
            src = work/(name+'.ax'); src.write_text(source)
            direct = work/'direct'
            checked([reference,src,'-O2','-o',direct])
            result = subprocess.run([direct], capture_output=True, text=True, timeout=40)
            if (result.returncode,result.stdout,result.stderr) != (0,answer,''):
                raise ValueError(f'{name}: baseline oracle mismatch: {result!r}')
            ref = dict(flags=['-O2'],returncode=result.returncode,stdout=result.stdout,
                       stdout_sha256=digest(result.stdout),stderr=result.stderr,binary_sha256=file_hash(direct))
            raw = checked([compiler,src,*FLAGS,'--emit-llvm'])
            marked = mark(raw,multi)
            ir = work/'raw.ll'; ir.write_text(marked)
            inst = work/'instrumented.ll'
            checked(['clang-18','-S','-emit-llvm',*TSAN_FLAGS,ir,'-o',inst])
            instrumented = inst.read_text()
            callback(instrumented,multi)
            exe = work/'native'
            wrappers = [WRAPPER,DISPATCH_WRAPPER] if multi else [WRAPPER]
            links = MULTI_LINK_FLAGS if multi else LINK_FLAGS
            checked(['clang-18',*TSAN_FLAGS,ir,*RUNTIME,*wrappers,*links,'-o',exe])
            row = dict(name=name,multi=multi,n=n,source_sha256=digest(source),reference=ref,
                       raw_ir=raw,raw_ir_sha256=digest(raw),marked_ir_sha256=digest(marked),
                       instrumented_ir=instrumented,instrumented_ir_sha256=digest(instrumented),
                       binary_sha256=file_hash(exe),runs=[])
            for mode in MODES:
                expected = marker(n,multi,mode)
                result = subprocess.run([exe],env=dict(os.environ,**SETTINGS,AXIOM_TEST_SETUP=mode),
                                        capture_output=True,text=True,timeout=40)
                if (result.returncode,result.stdout,result.stderr) != (0,answer,expected):
                    raise ValueError(f'{name}/{mode}: native result or lifecycle mismatch: {result!r}')
                row['runs'].append(dict(mode=mode,returncode=result.returncode,stdout=result.stdout,
                                        stdout_sha256=digest(result.stdout),stderr=result.stderr))
                print(f'PASS {name}/{mode}: {expected.strip()}',flush=True)
            record['cases'].append(row)
    count,runs = validate(record)
    with output.open('xb') as stream:
        stream.write(gzip.compress((json.dumps(record,separators=(',',':'))+'\n').encode(),mtime=0))
    print(f'PASS {count} O2 callback shapes, {runs} instrumented normal/fallback runs')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler', type=Path)
    parser.add_argument('reference', type=Path)
    parser.add_argument('provenance', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    verify(args.compiler.resolve(),args.reference.resolve(),args.provenance.resolve(),args.output.resolve())
