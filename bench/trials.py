"""Single-core benchmark protocol. The caller sets the working directory to the repo."""
import datetime, importlib.metadata, json, os, pathlib, platform, shlex, statistics, subprocess, tempfile
P=pathlib.Path
SIZES={'matmul':[128,256,512,1024], 'dot':[1000000,10000000], 'saxpy':[1000000,10000000],
       'sum':[10000000],'max':[10000000],'stencil':[512,1024]}
def host(core):
    data=dict(line.split(':',1) for line in P('/proc/cpuinfo').read_text().split('\n\n')[0].splitlines() if ':' in line)
    data={k.strip():v.strip() for k,v in data.items()}
    return dict(cpu=data['model name'],cores=os.cpu_count(),core=core,simd=[k for k in data['flags'].split() if k.startswith('avx')],
       ram=P('/proc/meminfo').read_text().splitlines()[0].split(':')[1].strip(),os=platform.platform(),
       llvm=subprocess.check_output(['llvm-config-18','--version'],text=True).strip(),python=platform.python_version(),
       numpy=importlib.metadata.version('numpy'),hyperfine=subprocess.check_output(['hyperfine','--version'],text=True).strip(),
       utc=datetime.datetime.now(datetime.timezone.utc).isoformat())
def stats(values):
    return dict(median_ms=statistics.median(values)*1000,sd_ms=statistics.stdev(values)*1000,min_ms=min(values)*1000)
def sample(cmd,core,runs=10):
    env=dict(os.environ,OPENBLAS_NUM_THREADS='1',OMP_NUM_THREADS='1',MKL_NUM_THREADS='1',BLIS_NUM_THREADS='1')
    with tempfile.TemporaryDirectory() as td:
        out=P(td)/'timing.json'
        command=['taskset','-c',str(core),'hyperfine','-N','--output=inherit','--style','none',
                 '--warmup','1','--runs',str(runs),'--export-json',out,shlex.join(map(str,cmd))]
        p=subprocess.run(command,env=env,capture_output=True,text=True)
        if p.returncode:
            raise RuntimeError(p.stderr)
        raw=json.loads(out.read_text())['results'][0]
        vals=list(map(float,p.stdout.split()))
        if len(vals)!=2*(runs+1) or len(set(vals[::2]))!=1 or min(vals[1::2])<=0:
            raise ValueError(f'bad trial output for {cmd}: {p.stdout[:500]}')
        times=vals[3::2]
        return dict(host=host(core),checksum=vals[0],kernel_seconds=times,warmup_seconds=vals[1],
                    kernel=stats(times),process=stats(raw['times']),hyperfine=raw)
def baseline(core,mode,folder='metrics/trials'):
    path=P(folder)
    path.mkdir(parents=True,exist_ok=True)
    for kind,sizes in SIZES.items():
        for n in reversed(sizes):
            output=path/f'{kind}-{n}-{mode}.json'
            print(output,flush=True)
            data=sample(['python3','bench/python/baseline.py',mode,kind,n],core)
            output.write_text(json.dumps(data,indent=2)+'\n')
if __name__=='__main__':
    import sys
    baseline(int(sys.argv[1]),sys.argv[2])
