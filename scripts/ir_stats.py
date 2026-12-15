#!/usr/bin/env python3
"""Measure compiler phases, IR size and loop vectorization."""
import json, os, pathlib, re, subprocess, time, statistics, sys
P=pathlib.Path
os.chdir(P(__file__).resolve().parents[1])
sys.path.insert(0,'bench')
from trials import SIZES,host
from run_bench import materialize
work=P('build/stats')
work.mkdir(exist_ok=True,parents=True)
exe=P('build/release/axc')
core=min(os.sched_getaffinity(0))
def invoke(src,*args):
    start=time.perf_counter_ns()
    p=subprocess.run(['taskset','-c',str(core),exe,src,*args],check=True,text=True,capture_output=True)
    wall=time.perf_counter_ns()-start
    phases={k:int(v) for k,v in re.findall(r'^(\w+) (\d+) ns$',p.stderr,re.M)}
    return p.stdout,p.stderr,dict(wall_ns=wall,phases_ns=phases)
def count(src,*args):
    ir=invoke(src,'--emit-llvm','-O0',*args)[0]
    # Count the simple, one-instruction-per-line IR emitted by Axiom at O0.
    subprocess.run(['llvm-as-18','-o',os.devnull],input=ir,text=True,check=True)
    return len(re.findall(r'^  (?![ ;])\S+',ir,re.M))
def stats():
    large=work/'large.ax'
    large.write_text('fn main() -> i64 {\n'+''.join(f'let x{i} = {i};\n' for i in range(99998))+'return 0; }\n')
    trials=[invoke(large,'--check','--time-passes')[2] for _ in range(5)]
    lines=len(large.read_text().splitlines())
    throughput=1e9*lines/statistics.median(sum(t['phases_ns'].values()) for t in trials)
    data=dict(host=host(core),frontend=dict(lines=lines,measurements=trials,lines_per_sec=throughput),kernels={},ab={})
    for folder in ['examples','tests/lit/opt','bench/kernels']:
        for src in sorted(P(folder).glob('*.ax')):
            data['ab'][str(src)]=dict(raw=count(src,'--no-fold','--no-dce'),
                                       folded=count(src,'--fold','--no-dce'),both=count(src,'--fold','--dce'))
    for kind,sizes in SIZES.items():
        for n in sizes:
            src=materialize(kind,n,work)
            item={}
            for mode in ['-O0','-O2']:
                out=work/'output'
                _,_,measurement=invoke(src,mode,'-march=native','--time-passes','-o',out)
                item[mode]=dict(**measurement,bytes=out.stat().st_size)
            ir,remarks,_=invoke(src,'--remarks','-O3','--unchecked','-march=native','--no-inline','--emit-llvm')
            # Each source defines one hot inner loop. Exclude initialization and checksums.
            found=re.findall(r'loop-vectorize ax\.kernel Vectorized: .*?width: (\d+)',remarks)
            section=re.search(r'^define [^\n]*?@ax\.kernel\(.*?^}',ir,re.M|re.S)
            widths=sorted(set(map(int,re.findall(r'<(\d+) x double>',section[0])))) if section else []
            item.update(remarks=remarks.splitlines(),hot_widths=list(map(int,found)),ir_double_widths=widths)
            data['kernels'][src.stem]=item
    P('metrics/ir.json').write_text(json.dumps(data,indent=2)+'\n')
if __name__=='__main__':
    stats()
