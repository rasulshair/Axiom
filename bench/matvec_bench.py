#!/usr/bin/env python3
"""Compare rectangular matrix-vector accumulation and two loop orders."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import shlex
import sys
import tempfile

from boundary_bench import ACCEPTED, THREADS, digest, host, parse_output, revision, sample

ROOT = Path(__file__).resolve().parents[1]
ROUNDS = 10
CAPTURE = '#!/bin/sh\nexec "$@" > "$AXIOM_CAPTURE-$HYPERFINE_ITERATION.stdout" 2> "$AXIOM_CAPTURE-$HYPERFINE_ITERATION.stderr"\n'
# Triplet around vector width, odd rectangular strides, a 64 KiB matrix
# boundary, and a transpose-shaped pair. Each is a different input shape.
CASES = ((3, 7, 8192), (3, 8, 8192), (3, 9, 8192),
         (31, 33, 256), (33, 31, 256),
         (64, 127, 32), (64, 128, 32), (64, 129, 32),
         (128, 64, 32))
CPP = 'bench/cpp/rect_matvec.cpp'
PYTHON = 'bench/python/rect_matvec.py'
COMMON = ['-O3', '-march=native']
GRAPH = [*COMMON, '--via-ir', '--ir-cprop', '--ir-dse']
MODES = {
    'cpp-row': ['-std=c++20', *COMMON, '-ffp-contract=off'],
    'cpp-column': ['-std=c++20', *COMMON, '-ffp-contract=off', '-DCOLUMN_ORDER'],
    'direct-row': [*COMMON, '--unchecked'],
    'graph-row-checked': GRAPH,
    'graph-row': [*GRAPH, '--unchecked'],
    'graph-row-slp': [*GRAPH, '--unchecked', '--ir-slp'],
    'graph-column-checked': GRAPH,
    'graph-column': [*GRAPH, '--unchecked'],
    'graph-column-slp': [*GRAPH, '--unchecked', '--ir-slp'],
    'python': [],
    'numpy': [],
}
COLUMN = {'cpp-column', 'graph-column-checked', 'graph-column', 'graph-column-slp'}
SOURCES = ('bench/matvec_bench.py', 'bench/boundary_bench.py', CPP, PYTHON,
           'include/axiom/backend.hpp', 'src/driver/main.cpp', 'src/backend/pipeline.cpp')


def source(rows, cols, repeats, column=False):
    # Both loop orders preserve the increasing k order for each output.
    outer, inner = ('k', 'i') if column else ('i', 'k')
    extent = {'i': rows, 'k': cols}
    return f'''fn kernel(a:[f64;{rows},{cols}], x:[f64;{cols}], y:mut [f64;{rows}]) {{
    for {outer} in 0..{extent[outer]} {{
        for {inner} in 0..{extent[inner]} {{ y[i] = y[i] + a[i,k]*x[k]; }}
    }}
}}
fn main()->i64 {{
    let mut a:[f64;{rows},{cols}];
    let mut x:[f64;{cols}];
    let mut y:[f64;{rows}];
    for i in 0..{rows} {{
        for k in 0..{cols} {{ a[i,k] = ((i*{cols}+k)%7-3) as f64; }}
        y[i] = (i%5-2) as f64;
    }}
    for k in 0..{cols} {{ x[k] = (k%11-5) as f64; }}
    let start = clock();
    for rep in 0..{repeats} {{ kernel(a,x,y); }}
    let elapsed = clock()-start;
    print(elapsed);
    for i in 0..{rows} {{ print(y[i]); }}
    return 0;
}}
'''


def expected(rows, cols, repeats):
    # Closed form over each dot product uses exact integer arithmetic;
    # inputs and all intermediate values fit exactly in binary64.
    return ''.join(f'{i%5-2 + repeats*sum(((i*cols+k)%7-3)*(k%11-5) for k in range(cols))}\n'
                   for i in range(rows)).encode()


def order(ordinal):
    # Grouped Hyperfine measurements, with mode order rotated across shapes.
    modes = list(MODES)
    offset = ordinal % len(modes)
    return modes[offset:]+modes[:offset]


def machine(core):
    data=host(core)
    mem=Path('/proc/meminfo').read_text().splitlines()
    total=next(int(line.split()[1]) for line in mem if line.startswith('MemTotal:'))
    data.update(logical_cpus=os.cpu_count(),allowed_cpus=sorted(os.sched_getaffinity(0)),
                visible_mem_kib=total,
                llvm=subprocess.check_output(['llvm-config-18','--version'],text=True).strip(),
                hyperfine=subprocess.check_output(['hyperfine','--version'],text=True).strip())
    return data


def hyperfine_samples(folder, mode, command, oracle, core):
    capture=folder/'capture';capture.write_text(CAPTURE);capture.chmod(0o700)
    prefix=folder/mode
    raw_file=folder/(mode+'-hyperfine.json')
    command_text=shlex.join([str(capture),*map(str,command)])
    run=subprocess.run(['taskset','-c',str(core),'hyperfine','-N','--style','none','--warmup','1',
                        '--runs',str(ROUNDS),'--export-json',str(raw_file),command_text],
                       env=dict(os.environ,**THREADS,AXIOM_CAPTURE=str(prefix)),capture_output=True,check=True,timeout=180)
    raw=json.loads(raw_file.read_text())
    if len(raw['results'])!=1:
        raise ValueError('unexpected Hyperfine command inventory')
    result=raw['results'][0]
    if result['command']!=command_text or result['exit_codes']!=[0]*ROUNDS or len(result['times'])!=ROUNDS:
        raise ValueError('unexpected Hyperfine result')
    rows=[]
    for number in range(-1,ROUNDS):
        suffix='warmup-0' if number==-1 else str(number)
        out=Path(str(prefix)+'-'+suffix+'.stdout').read_bytes()
        err=Path(str(prefix)+'-'+suffix+'.stderr').read_bytes()
        if err:raise ValueError('benchmark wrote stderr')
        elapsed=parse_output(out,oracle)
        row=dict(round=number,returncode=0,stderr_sha256=digest(err),stdout_sha256=digest(out),
                 output_sha256=digest(oracle),kernel_seconds=elapsed)
        if number>=0:
            row['wall_ns']=round(result['times'][number]*1e9)
        rows.append(row)
    # Hyperfine's warnings (if any) and raw result retained. Its process times
    # include the tiny exec/capture wrapper, not a claim of isolated kernel time.
    return dict(mode=mode,hyperfine=result,hyperfine_stdout=run.stdout.decode(),
                hyperfine_stderr=run.stderr.decode(),samples=rows)


def record(compiler, reference, core, output):
    if core not in os.sched_getaffinity(0):
        raise ValueError('CPU is unavailable')
    if revision(reference.parents[2]) != ACCEPTED:
        raise ValueError('reference must be built from accepted revision')
    if output.exists():
        raise FileExistsError(output)
    data = dict(schema=2, utc=datetime.now(timezone.utc).isoformat(), revision=revision(ROOT),
                accepted=ACCEPTED, compiler_sha256=digest(compiler.read_bytes()),
                reference_sha256=digest(reference.read_bytes()),
                sources={p:digest((ROOT/p).read_bytes()) for p in SOURCES},
                host=machine(core), modes=MODES, rounds=ROUNDS, warmups=1,
                capture_source=CAPTURE,capture_sha256=digest(CAPTURE.encode()),cases=[])
    with tempfile.TemporaryDirectory(prefix='axiom-matvec-') as tmp:
        folder=Path(tmp)
        for ordinal,(rows,cols,repeats) in enumerate(CASES):
            ax_row=folder/'row.ax'; ax_col=folder/'column.ax'
            ax_row.write_text(source(rows,cols,repeats)); ax_col.write_text(source(rows,cols,repeats,True))
            oracle=expected(rows,cols,repeats); binaries={}; commands={}
            for mode,flags in MODES.items():
                exe=folder/mode
                if mode in ('python','numpy'):
                    commands[mode]=[sys.executable, ROOT/PYTHON, mode, rows, cols, repeats]
                    continue
                if mode.startswith('cpp-'):
                    cmd=['clang++-18',*flags,f'-DROWS={rows}',f'-DCOLS={cols}',f'-DREPEATS={repeats}',ROOT/CPP]
                else:
                    cmd=[compiler,ax_col if mode in COLUMN else ax_row,*flags]
                subprocess.run([*cmd,'-o',exe],check=True)
                binaries[mode]=digest(exe.read_bytes()); commands[mode]=[exe]
            ref_exe=folder/'accepted'
            subprocess.run([reference,ax_row,*MODES['direct-row'],'-o',ref_exe],check=True)
            ref=sample([ref_exe],oracle,core);ref['binary_sha256']=digest(ref_exe.read_bytes())
            mode_runs=[]
            for mode in order(ordinal):
                mode_runs.append(hyperfine_samples(folder,mode,commands[mode],oracle,core))
            data['cases'].append(dict(rows=rows,cols=cols,repeats=repeats,
                                      row_sha256=digest(ax_row.read_bytes()),column_sha256=digest(ax_col.read_bytes()),
                                      expected_sha256=digest(oracle),binaries=binaries,reference=ref,mode_runs=mode_runs))
            print(f'PASS matvec {rows}x{cols}, {sum(len(v["samples"]) for v in mode_runs)} full outputs + accepted',flush=True)
            partial=output.with_suffix('.partial.json')
            partial.write_text(json.dumps(data,separators=(',',':'))+'\n')
    with output.open('x') as stream:
        json.dump(data,stream,separators=(',',':'));stream.write('\n')
    partial.unlink()


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler',type=Path,required=True)
    parser.add_argument('--reference',type=Path,required=True)
    parser.add_argument('--core',type=int,default=min(os.sched_getaffinity(0)))
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args()
    record(args.compiler.resolve(),args.reference.resolve(),args.core,args.output.resolve())
