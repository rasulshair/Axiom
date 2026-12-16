#!/usr/bin/env python3
"""Build specialized inputs, compare numerical results and preserve every trial."""
import argparse, hashlib, json, math, os, pathlib, re, statistics, subprocess
from trials import SIZES, baseline, sample, stats
P = pathlib.Path
ROOT=P(__file__).resolve().parents[1]
MODES={'o0':['-O0'],'o2':['-O2'],'checked':['-O3'],'axiom':['-O3','--unchecked']}
def specialized_source(kind,n):
    """Return the exact program text used for a fixed benchmark shape."""
    source=(P('bench/kernels')/f'{kind}.ax').read_text()
    extent=re.search(r'\[f64;\s*(\d+)',source)[1]
    return re.sub(r'\b'+extent+r'\b',str(n),source)

def materialize(kind,n,work):
    dest=work/f'{kind}-{n}.ax'
    dest.write_text(specialized_source(kind,n))
    return dest

def native(core,axc,cpp,work,folder):
    for kind,sizes in SIZES.items():
        for n in reversed(sizes):
            src=materialize(kind,n,work)
            out=work/f'{kind}-{n}'
            for mode in ['cpp','axiom','checked','o2','o0']:
                path=folder/f'{kind}-{n}-{mode}.json'
                print(path,flush=True)
                command=[cpp,kind,str(n)]
                if mode!='cpp':
                    subprocess.run([axc,src,*MODES[mode],'-march=native','-o',out],check=True)
                    command=[out]
                result=sample(command,core)
                result['flags']=MODES[mode]+['-march=native'] if mode!='cpp' else ['-O3','-march=native']
                result['input_sha256']=hashlib.sha256(src.read_bytes()).hexdigest()
                if mode=='cpp':
                    expected=result['checksum']
                elif not math.isclose(result['checksum'],expected,rel_tol=1e-9):
                    raise ValueError((kind,n,mode,result['checksum'],expected))
                path.write_text(json.dumps(result,indent=2)+'\n')

def read_trial(path, mode, source_hash, kind, size):
    """Check sample pairs and provenance before using cached summaries."""
    def positive(value):
        return type(value) in (float, int) and math.isfinite(value) and value > 0

    try:
        trial = json.loads(path.read_text())
        if mode == 'cpp':
            command = f'build/bench/cpp {kind} {size}'
        elif mode in MODES:
            command = f'build/bench/{kind}-{size}'
        else:
            command = f'python3 bench/python/baseline.py {mode} {kind} {size}'
        if trial['hyperfine']['command'] != command:
            raise ValueError('command does not match the case and baseline')
        host = trial['host']
        if type(host['core']) is not int or host['core'] < 0:
            raise ValueError('invalid CPU pin')
        if mode in MODES and trial['input_sha256'] != source_hash:
            raise ValueError('stale Axiom source')
        if mode in MODES or mode == 'cpp':
            expected = MODES.get(mode, ['-O3']) + ['-march=native']
            if trial['flags'] != expected:
                raise ValueError(f'expected flags {expected}')
        if not positive(trial['warmup_seconds']) or not math.isfinite(trial['checksum']):
            raise ValueError('invalid warmup or checksum')
        kernel = trial['kernel_seconds']
        process = trial['hyperfine']['times']
        exits = trial['hyperfine']['exit_codes']
        if len(kernel) < 10 or len(kernel) != len(process) or len(exits) != len(kernel):
            raise ValueError('need at least ten paired kernel and process measurements')
        if any(type(code) is not int or code != 0 for code in exits):
            raise ValueError('unsuccessful process sample')
        for kind, times in [('kernel', kernel), ('process', process)]:
            if not all(map(positive, times)) or stats(times) != trial[kind]:
                raise ValueError(f'invalid {kind} samples or statistics')
        return trial
    except (KeyError, TypeError, ValueError, OverflowError) as error:
        raise ValueError(f'{path}: {error}') from error


def validated_rows(folder):
    """Rebuild all rows in protocol order without writing any output."""
    rows=[]
    machine = None
    # Separate baseline stages may share a machine but use different CPU pins.
    identity = ('cpu', 'simd', 'os', 'llvm', 'hyperfine', 'python', 'numpy')
    for k,sizes in SIZES.items():
        for n in sizes:
            digest = hashlib.sha256(specialized_source(k, n).encode()).hexdigest()
            trials = {}
            for mode in ['cpp', 'python', 'numpy', *MODES]:
                path = folder / f'{k}-{n}-{mode}.json'
                trials[mode] = read_trial(path, mode, digest, k, n)
                host = trials[mode]['host']
                current = tuple(host.get(key) for key in identity)
                if None in current or (machine is not None and machine != current):
                    raise ValueError(f'{path}: incompatible host or toolchain')
                machine = current
                if mode in MODES and host['core'] != trials['cpp']['host']['core']:
                    raise ValueError(f'{path}: native comparison changed CPU pin')
                ref = trials['cpp']['checksum']
                if not math.isclose(trials[mode]['checksum'], ref, rel_tol=1e-9):
                    raise ValueError(f'{path}: checksum differs from C++')
            t={m:data['kernel']['median_ms'] for m,data in trials.items()}
            times={m:{'kernel':data['kernel'],'process':data['process']} for m,data in trials.items()}
            rows.append(dict(kernel=k,n=n,checksum=ref,times=times,ms=t,ratio=t['axiom']/t['cpp'],
                python_speedup=t['python']/t['axiom'],o3_over_o0=t['o0']/t['checked'],
                checks_ratio=t['checked']/t['axiom'],gflops=2*n**3/(t['axiom']*1e6) if k=='matmul' else None))
    return rows


def combine(folder):
    """Publish benchmark tables only after the complete input set validates."""
    rows = validated_rows(folder)
    P('metrics/bench.json').write_text(json.dumps(rows,indent=2)+'\n')
    lines=['# Numerical kernels','',
       'Kernel medians in milliseconds. The C++ and Axiom loops use the same algorithm. '
       'Axiom uses -O3 -march=native --unchecked in the comparison. The checked column keeps bounds checking enabled. '
       'See [individual samples](trials) for host data, checksums and process times, including startup and initialization.','',
       '|Kernel|Size|Axiom|Checked|C++|Ratio|Python|Speedup|NumPy|GFLOP/s|',
       '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        m=r['ms']
        rate=f"{r['gflops']:.2f}" if r['gflops'] else '—'
        lines.append(f"|{r['kernel']}|{r['n']:,}|{m['axiom']:.4f}|{m['checked']:.4f}|{m['cpp']:.4f}|{r['ratio']:.3f}×|{m['python']:.3f}|{r['python_speedup']:.1f}×|{m['numpy']:.4f}|{rate}|")
    lines+=['','## Cost of optimization and checks','',
        '|Kernel|Size|O0 ms|O2 ms|O3 ms|O0 / O3|Checked / unchecked|','|---|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        m=r['ms']
        lines.append(f"|{r['kernel']}|{r['n']:,}|{m['o0']:.4f}|{m['o2']:.4f}|{m['checked']:.4f}|{r['o3_over_o0']:.2f}×|{r['checks_ratio']:.2f}×|")
    lines+=['','## Dispersion and process times','',
        'All times below are in milliseconds. SD is the sample standard deviation.','',
        '|Kernel|Size|Build|Kernel median|SD|Min|Process median|SD|Min|','|---|---:|---|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        for mode,groups in r['times'].items():
            nums=[groups[g][f] for g in ['kernel','process'] for f in ['median_ms','sd_ms','min_ms']]
            lines.append(f"|{r['kernel']}|{r['n']:,}|{mode}|"+'|'.join(f'{x:.4f}' for x in nums)+'|')
    P('metrics/BENCHMARKS.md').write_text('\n'.join(lines)+'\n')
    if P('scripts/collect_metrics.py').exists():
        subprocess.run(['python3','scripts/collect_metrics.py'],check=True)
    else:
        P('metrics/RESULTS.md').write_text('\n'.join(lines)+'\n')

if __name__=='__main__':
    os.chdir(ROOT)
    p=argparse.ArgumentParser()
    p.add_argument('--core',type=int,default=min(os.sched_getaffinity(0)))
    p.add_argument('--stage',choices=['all','native','python','numpy','report'],default='all')
    a=p.parse_args()
    folder=P('metrics/trials')
    work=P('build/bench')
    for path in [folder,work]:
        path.mkdir(exist_ok=True,parents=True)
    if a.stage in ('native','all'):
        cpp=work/'cpp'
        subprocess.run(['clang++-18','-std=c++20','-O3','-march=native','bench/cpp/reference.cpp','-o',cpp],check=True)
        native(a.core,P('build/release/axc'),cpp,work,folder)
    for mode in ['python','numpy']:
        if a.stage in (mode,'all'):
            baseline(a.core,mode)
    if a.stage in ('report','all'):
        combine(folder)
