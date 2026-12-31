#!/usr/bin/env python3
"""Instrument actual recursive callbacks and observe synchronous team reuse."""
import argparse
import gzip
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from verify_parallel_schedule import (ROOT, TSAN_FLAGS, RUNTIME, WRAPPER, LINK_FLAGS as TEAM_LINK,
                                      SETTINGS, MODES, SOURCES as TEAM_SOURCES)
from parallel_recursive import (SOURCES as NATIVE_SOURCES, CASES, LEVELS, program, flags,
                                callback_names, inspect_ir, record_base, digest, file_hash, checked)

DISPATCH_WRAPPER = 'tests/parallel_recursive_wrapper.c'
LINK_FLAGS = [*TEAM_LINK,'-Wl,--wrap=ax_team_run']
SOURCES = tuple(dict.fromkeys((*NATIVE_SOURCES,*TEAM_SOURCES,'tests/parallel_codegen.py',
                              DISPATCH_WRAPPER,'scripts/verify_parallel_recursive_race.py')))


def eligible_cases():
    return [(kind,n,depth,opt) for kind,n,depth in CASES if kind not in ('empty','trap') for opt in LEVELS]


def mark(raw,kind):
    inspect_ir(raw,kind,'parallel-all')
    marked,count=re.subn(r'(?m)^(define [^\n]*?) \{$',r'\1 sanitize_thread {',raw)
    if not count or count!=sum(line.startswith('define ') for line in raw.splitlines()):
        raise ValueError('recursive definitions not instrumentable')
    return marked


def instrumented_callbacks(inst,kind):
    bodies=re.findall(r'^define [^\n]*@ax\.parallel\.([^.(]+)\.[^\n]*\n(.*?)^}',inst,re.M|re.S)
    if sorted(name for name,_ in bodies)!=callback_names(kind,'parallel-all'):
        raise ValueError('recursive instrumented callback inventory')
    for name,body in bodies:
        if not re.search(r'call void @__tsan_read\d+',body) or not re.search(r'call void @__tsan_write\d+',body):
            raise ValueError(f'{name}: recursive callback memory access not instrumented')


def marker(kind,n,depth,mode):
    trace='A'*depth if kind=='alias' else 'A'*depth+'B'*depth
    fallback=mode=='fail-second'
    return (f'axiom-test-recursive runs={len(trace)} trace={trace} distinct={1 if kind=="alias" else 2} '
            f'stable_team=1 stable_count=1 count={n} null_runs={len(trace) if fallback else 0} '
            f'team_size={1 if fallback else 32} stable_size=1 successful={len(trace)}\n'+MODES[mode])


def verify(compiler,reference,provenance,output):
    if output.exists():
        raise FileExistsError(output)
    from parallel_o2_composed_evidence import validate_provenance
    from parallel_recursive_race_evidence import validate
    record=record_base(compiler,reference,json.loads(provenance.read_text()),SOURCES)
    validate_provenance(record,ROOT,SOURCES)
    record.update(clang=checked(['clang-18','--version']).splitlines()[0],tsan_flags=TSAN_FLAGS,
                  link_flags=LINK_FLAGS,settings=SETTINGS,rows=[])
    with tempfile.TemporaryDirectory(prefix='axiom-recursive-tsan-') as directory:
        work=Path(directory)
        for kind,n,depth,opt in eligible_cases():
            source,answer,error=program(kind,n,depth)
            if error:
                raise ValueError('trapping case cannot be a normal-exit lifecycle record')
            src=work/'recursion.ax';src.write_text(source)
            direct=work/'direct'
            checked([reference,src,opt,'-o',direct])
            result=subprocess.run([direct],capture_output=True,text=True,timeout=40)
            if (result.returncode,result.stdout,result.stderr)!=(0,answer,''):
                raise ValueError('recursive accepted reference oracle')
            ref=dict(flags=[opt],returncode=result.returncode,stdout=result.stdout,
                     stderr=result.stderr,binary_sha256=file_hash(direct))
            command_flags=flags(opt,'parallel-all')
            raw=checked([compiler,src,*command_flags,'--emit-llvm'])
            marked=mark(raw,kind)
            ir=work/'raw.ll';ir.write_text(marked)
            inst_path=work/'instrumented.ll'
            checked(['clang-18','-S','-emit-llvm',*TSAN_FLAGS,ir,'-o',inst_path])
            inst=inst_path.read_text()
            instrumented_callbacks(inst,kind)
            exe=work/'native'
            checked(['clang-18',*TSAN_FLAGS,ir,*RUNTIME,WRAPPER,DISPATCH_WRAPPER,*LINK_FLAGS,'-o',exe])
            row=dict(kind=kind,n=n,depth=depth,opt=opt,flags=command_flags,source_sha256=digest(source),
                     reference=ref,raw_ir=raw,raw_ir_sha256=digest(raw),marked_ir_sha256=digest(marked),
                     instrumented_ir=inst,instrumented_ir_sha256=digest(inst),binary_sha256=file_hash(exe),runs=[])
            for mode in MODES:
                observed=subprocess.run([exe],env=dict(os.environ,**SETTINGS,AXIOM_TEST_SETUP=mode),
                                        capture_output=True,text=True,timeout=40)
                expect=marker(kind,n,depth,mode)
                if (observed.returncode,observed.stdout,observed.stderr)!=(0,answer,expect):
                    raise ValueError(f'{kind}/{opt}/{mode}: observed wrong lifecycle or output: {observed.stderr!r}')
                row['runs'].append(dict(mode=mode,returncode=observed.returncode,stdout=observed.stdout,
                                        stderr=observed.stderr))
                print(f'PASS {kind}-{n}-{depth}/{opt}/{mode}: {expect.strip()}',flush=True)
            record['rows'].append(row)
    shapes,runs=validate(record)
    with output.open('xb') as stream:
        stream.write(gzip.compress((json.dumps(record,separators=(',',':'))+'\n').encode(),mtime=0))
    print(f'PASS {shapes} recursive level/shape pairs, {runs} actual instrumented runs')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('compiler','reference','provenance','output'):
        p.add_argument(name,type=Path)
    a=p.parse_args()
    verify(a.compiler.resolve(),a.reference.resolve(),a.provenance.resolve(),a.output.resolve())
