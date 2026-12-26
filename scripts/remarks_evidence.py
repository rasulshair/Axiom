"""Validate real source-remark regression and exact artifact comparisons."""
import hashlib
from pathlib import Path
import re
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'tests'),str(ROOT/'bench')]
from remarks_locations import COMMON, GRAPH, MODES, N, REPEATS, source


def need(condition,detail):
    if not condition:
        raise ValueError('source remarks: '+detail)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def sha(value):
    return isinstance(value,str) and bool(re.fullmatch(r'[a-f0-9]{64}',value))


def locations(remarks,filename,line_count):
    need(isinstance(remarks,list),'remark inventory')
    for line in remarks:
        need(isinstance(line,str) and line.startswith(('loop-vectorize ','slp-vectorizer ')),
             'remark pass')
        if line.endswith('[source unavailable]'):
            continue
        m=re.search(r'\[source '+re.escape(filename)+r':(\d+):(\d+)\]$',line)
        need(m is not None and 1<=int(m[1])<=line_count,'source anchor')


def validate(data,root=ROOT):
    need(type(data.get('schema')) is int and data['schema']==1
         and data.get('baseline_revision')=='a6fb2163101d312d36cf51fc5c5e3414d471a0bc'
         and sha(data.get('baseline_sha256')) and sha(data.get('candidate_sha256'))
         and data['baseline_sha256']!=data['candidate_sha256']
         and data.get('test_sha256')==digest((root/'tests/remarks_locations.py').read_bytes()),
         'provenance')
    red=data.get('red',{})
    need(type(red.get('returncode')) is int and red['returncode']==1 and red.get('stdout')==''
         and isinstance(red.get('stderr'),str) and red['stderr'].rstrip().endswith(
             'AssertionError: initialization-loop remark lacks true source anchor'),'red observation')
    green=data.get('green',{})
    need(green.get('schema')==1 and green.get('compiler_sha256')==data['candidate_sha256'],'green provenance')
    rows=green.get('rows',[])
    need([r.get('mode') for r in rows]==[*MODES,'outlined-worker'],'green mode inventory')
    for r,(mode,flags) in zip(rows,MODES.items()):
        need(r.get('flags')==flags and r.get('source_sha256')==digest(source(N,REPEATS).encode())
             and all(sha(r.get(key)) for key in ('llvm_sha256','asm_sha256','binary_sha256')),
             'green artifact identity')
        locations(r.get('remarks'),'source with spaces.ax',len(source(N,REPEATS).splitlines()))
        remarks=r['remarks']
        need(any('Vectorized:' in line and '[source source with spaces.ax:7:9]' in line for line in remarks),
             'initialization source anchor')
        if mode=='late':
            need(any('Vectorized:' in line and '[source source with spaces.ax:2:9]' in line for line in remarks),
                 'late kernel source anchor')
        else:
            need(any('CantReorderFPOps:' in line and '[source source with spaces.ax:2:38]' in line for line in remarks),
                 'order-sensitive kernel source anchor')
    worker=rows[-1];fixture=root/'examples/parallel.ax'
    need(worker.get('flags')==['-O3','-mavx2','--via-ir','--parallel-workers','4']
         and worker.get('source_sha256')==digest(fixture.read_bytes())
         and sha(worker.get('llvm_sha256')) and sha(worker.get('binary_sha256')),'worker identity')
    locations(worker.get('remarks'),fixture.name,len(fixture.read_text().splitlines()))
    need(any(re.search(r'ax\.parallel\.scaled_sum\.1 Vectorized:.*\[source parallel\.ax:2:9\]',r)
             for r in worker['remarks']),'outlined loop source anchor')
    # This is evidence from revision 11ff773, not a scan of today's
    # examples. Adding a new example must neither invalidate a historical
    # measurement nor retroactively claim that it was measured then.
    corpus=[root/name for name in (
        'bench/kernels/dot.ax', 'bench/kernels/matmul.ax', 'bench/kernels/max.ax',
        'bench/kernels/saxpy.ax', 'bench/kernels/stencil.ax', 'bench/kernels/sum.ax',
        'examples/branches.ax', 'examples/dot.ax', 'examples/factorial.ax',
        'examples/fit.ax', 'examples/matmul.ax', 'examples/matvec.ax',
        'examples/mean.ax', 'examples/parallel.ax',
    )]
    modes={'direct':COMMON,'graph':GRAPH,'slp':[*GRAPH,'--ir-slp'],
           'parallel':['-O3','-mavx2','--unchecked','--via-ir','--parallel-workers','4']}
    pairs=[(f,mode,flags) for f in corpus for mode,flags in modes.items()]
    comparisons=data.get('comparisons',[])
    need(len(comparisons)==len(pairs),'comparison inventory')
    for r,(f,mode,flags) in zip(comparisons,pairs):
        need(r.get('file')==f.relative_to(root).as_posix() and r.get('mode')==mode and r.get('flags')==flags
             and r.get('source_sha256')==digest(f.read_bytes()),'comparison source')
        ir=r.get('baseline_ir_sha256')
        need(sha(ir) and ir==r.get('candidate_ir_sha256')==r.get('remarks_ir_sha256'),'changed LLVM IR')
        locations(r.get('remarks'),f.name,len(f.read_text().splitlines()))
    levels=data.get('level_comparisons',[])
    level_pairs=[(root/'examples'/name,level,route,[f'-O{level}',*flags])
                 for name in ('mean.ax','matvec.ax','parallel.ax') for level in range(4)
                 for route,flags in [('direct',[]),('graph',['--via-ir','--ir-cprop','--ir-dse'])]]
    need(len(levels)==len(level_pairs),'level comparison inventory')
    for r,(f,level,route,flags) in zip(levels,level_pairs):
        need(r.get('file')==f.relative_to(root).as_posix() and r.get('level')==level
             and r.get('route')==route and r.get('flags')==flags
             and r.get('source_sha256')==digest(f.read_bytes()),'level comparison source')
        need(sha(r.get('plain_ir_sha256')) and r['plain_ir_sha256']==r.get('remarks_ir_sha256'),
             'level changed LLVM IR')
        locations(r.get('remarks'),f.name,len(f.read_text().splitlines()))
        if level==0:
            need(not r['remarks'],'unexpected O0 remark')
    return len(rows),len(comparisons),len(levels)
