"""Test the opt-in outlined loop against independent per-element results."""
from pathlib import Path
import subprocess
import shutil
import argparse
import os
import tempfile


def run(args, **kw):
    return subprocess.run(args, capture_output=True,text=True,timeout=60,**kw)


def program(n):
    return f'''fn k(a:[f64;{n}],b:[f64;{n}],c:mut [f64;{n}]) {{
    for i in 0..{n} {{ c[i]=a[i]+2.0*b[i]; }}
}}
fn main()->i64 {{
    let mut a:[f64;{n}];let mut b:[f64;{n}];let mut c:[f64;{n}];
    for i in 0..{n} {{ a[i]=(i%7) as f64;b[i]=(i%5) as f64; }}
    k(a,b,c);
    for i in 0..{n} {{print(c[i]);}}
    return 0;
}}
'''


def compile_run(axc, source, output, flags):
    r=run([axc,str(source),'-o',str(output),*flags],check=True)
    assert not r.stderr, r.stderr
    result=run([str(output)],check=True)
    assert not result.stderr, result.stderr
    return result.stdout


def main(axc, linker, sanitized):
    axc=str(Path(axc).resolve())
    with tempfile.TemporaryDirectory(prefix='parallel native ') as tmp:
        folder=Path(tmp);source=folder/'kernel with spaces.ax';output=folder/'native output'
        for n in (1,17,257,8193):
            source.write_text(program(n))
            expected=''.join(f'{i%7+2*(i%5)}\n' for i in range(n))
            assert compile_run(axc,source,output,['-O3'])==expected
            for workers in (1,2,4,8):
                flags=['--via-ir','--parallel-workers',str(workers)]
                assert compile_run(axc,source,output,['-O0',*flags])==expected
                assert compile_run(axc,source,output,['-O3',*flags])==expected
            ir=run([axc,str(source),'--via-ir','--parallel-workers','4','--emit-llvm','-O0'],check=True).stdout
            assert '@ax_team_create' in ir and '@ax_team_run' in ir and '@ax_team_destroy' in ir
            assert 'ax.parallel.k.' in ir
            assert 'ax.parallel.main.' not in ir
            serial=run([axc,str(source),'--via-ir','--parallel-workers','1','--emit-llvm'],check=True).stdout
            assert '@ax_team_run' not in serial
            assert compile_run(axc,source,output,['-O3','--via-ir','--parallel-workers','4','--ir-cprop','--ir-dse'])==expected
        # Two eligible loops share a single process-owned team, while a
        # scalar reduction remains serial. Force partial pthread setup failure
        # in an actual generated object and confirm the fallback callback.
        sample=Path(__file__).resolve().parents[1]/'examples/parallel.ax'
        if not sample.exists():
            sample=Path(__file__).resolve().parent/'Axiom/examples/parallel.ax'
        source.write_text(sample.read_text())
        launcher=sample.parents[1]/'axiom'
        env=dict(os.environ,AXIOM_AXC=axc)
        launched=run([str(launcher),'run',str(source),'-O3','--via-ir','--parallel-workers=4'],env=env,check=True)
        assert launched.stdout=='20\n204\n' and not launched.stderr
        invalid=run([str(launcher),'run',str(source),'--parallel-workers=4'],env=env)
        assert invalid.returncode==2 and 'requires --via-ir' in invalid.stderr
        flags=['--via-ir','--parallel-workers','4','-O0']
        # Direct axc accepts the same equals spelling documented by the
        # launcher. Both spellings retain the exact opt-in route and result.
        equal_flags=['--via-ir','--parallel-workers=4','-O0']
        spaced_ir=run([axc,str(source),*flags,'--emit-llvm'],check=True).stdout
        equal_ir=run([axc,str(source),*equal_flags,'--emit-llvm'],check=True).stdout
        assert equal_ir==spaced_ir
        assert compile_run(axc,source,output,equal_flags)=='20\n204\n'
        for worker in (1,32):
            spaced=['--via-ir','--parallel-workers',str(worker),'-O3']
            equal=['--via-ir',f'--parallel-workers={worker}','-O3']
            assert run([axc,str(source),*spaced,'--emit-llvm'],check=True).stdout==run([axc,str(source),*equal,'--emit-llvm'],check=True).stdout
            assert compile_run(axc,source,output,equal)=='20\n204\n'
        for bad_count in ('','0','33','-1','4x','+4',' 4'):
            bad=run([axc,str(source),'--via-ir',f'--parallel-workers={bad_count}'])
            assert bad.returncode==1 and 'expected worker count from 1 through 32' in bad.stderr and not bad.stdout
        for duplicate in (['--parallel-workers=4','--parallel-workers','2'],
                          ['--parallel-workers','4','--parallel-workers=2'],
                          ['--parallel-workers=4','--parallel-workers=2']):
            bad=run([axc,str(source),'--via-ir',*duplicate])
            assert bad.returncode==1 and 'expected one worker count from 1 through 32' in bad.stderr and not bad.stdout
        bad=run([axc,str(source),'--parallel-workers=4'])
        assert bad.returncode==1 and 'requires native compilation with --via-ir' in bad.stderr and not bad.stdout
        ir=spaced_ir
        assert ir.count('call zeroext i1 @ax_team_create')==1
        assert ir.count('call zeroext i1 @ax_team_run')==2
        assert ir.count('call void @ax_team_destroy')==1
        assert 'ax.parallel.total.' not in ir
        obj=folder/'fallback.o'
        run([axc,str(source),*flags,'-c','-o',str(obj)],check=True)
        wrapper=folder/'fallback.c'
        wrapper.write_text(r"""#include <pthread.h>
#include <errno.h>
#include <stdio.h>
int __real_pthread_create(pthread_t *, const pthread_attr_t *, void *(*)(void *), void *);
int __wrap_pthread_create(pthread_t *t, const pthread_attr_t *a, void *(*f)(void *), void *p) {
    static int attempts;
    if (++attempts == 2) {
        fputs("injected setup failure\n", stderr);
        return EAGAIN;
    }
    return __real_pthread_create(t,a,f,p);
}
""")
        build=Path(axc).parent
        run([linker,str(wrapper),str(obj),str(build/'libaxiom_rt.a'),
             str(build/'libaxiom_parallel_rt.a'),'-pthread','-lm','-Wl,--wrap=pthread_create',
             *(['-fsanitize=address,undefined'] if sanitized else []),'-o',str(output)],check=True)
        fallback=run([str(output)],check=True)
        assert fallback.stdout=='20\n204\n' and fallback.stderr=='injected setup failure\n'
        # The serial compiler and a test-disabled installation need no extra archive.
        relocated=folder/'minimal'
        relocated.mkdir()
        shutil.copy2(axc,relocated/'axc')
        shutil.copy2(build/'libaxiom_rt.a',relocated/'libaxiom_rt.a')
        failed=run([str(relocated/'axc'),str(source),*flags,'-o',str(output)])
        assert failed.returncode==1 and 'missing experimental parallel runtime' in failed.stderr
        assert compile_run(str(relocated/'axc'),source,output,['--via-ir','--parallel-workers','1'])=='20\n204\n'
        # Recursive serial calls pass the same team; no callback may call a function.
        source.write_text("""fn fill(n:i64,z:mut [f64;17]){
  if n>0{for i in 0..17{z[i]=i as f64;} fill(n-1,z);}
}
fn main()->i64{let mut z:[f64;17];fill(4,z);print(z[16]);return 0;}""")
        assert compile_run(axc,source,output,['--via-ir','--parallel-workers','4','-O3'])=='16\n'
        # FP operation order within each element is observable near cancellation.
        source.write_text("""fn k(a:[f64;17],b:[f64;17],z:mut [f64;17]){
   for i in 0..17{z[i]=(a[i]+b[i])+1.0;}
}
fn main()->i64{let mut a:[f64;17];let mut b:[f64;17];let mut z:[f64;17];
   for i in 0..17{a[i]=1.0e16;b[i]=-1.0e16;}k(a,b,z);
   for i in 0..17{print(z[i]);}return 0;}""")
        for w in (1,2,4,8):
            assert compile_run(axc,source,output,['--via-ir','--parallel-workers',str(w),'-O3'])=='1\n'*17
        source.write_text("""fn k(a:[f64;17],z:mut [f64;17]){for i in 0..17{z[i]=a[i]+1.0;}}
fn main()->i64{let mut a:[f64;17];a[0]=5.0;k(a,a);print(a[0]);return 0;}""")
        assert compile_run(axc,source,output,['--via-ir','--parallel-workers','4','-O3'])=='6\n'
        ir=run([axc,str(source),'--via-ir','--parallel-workers','4','--emit-llvm','-O0'],check=True).stdout
        assert '@ax_team_run' not in ir
        # Aliased shifted reads must retain the original dependence and order.
        source.write_text('''fn shift(a:[f64;17],b:mut [f64;17]){
    for i in 1..17 {b[i]=a[i-1]+1.0;}
}
fn main()->i64{let mut a:[f64;17];a[0]=1.0;shift(a,a);print(a[16]);return 0;}
''')
        flags=['--via-ir','--parallel-workers','4','-O3']
        assert compile_run(axc,source,output,flags)=='17\n'
        ir=run([axc,str(source),*flags,'--emit-llvm'],check=True).stdout
        assert '@ax_team_run' not in ir
        # Out-of-bounds source keeps the exact checked serial diagnostic.
        source.write_text('fn main()->i64{let a:[f64;17];let mut c:[f64;17];for i in 0..18{c[i]=a[i];}return 0;}')
        for workers in (1,4):
            run([axc,str(source),'--via-ir','--parallel-workers',str(workers),'-o',str(output)],check=True)
            failed=run([str(output)])
            assert failed.returncode!=0 and 'index 17' in failed.stderr
            if workers==1: diagnostic=failed.stderr
            else: assert failed.stderr==diagnostic
        for args in (['--parallel-workers','4'],['--via-ir','--parallel-workers','0'],
                     ['--via-ir','--parallel-workers','33'],['--via-ir','--parallel-workers','x'],
                     ['--via-ir','--parallel-workers'],['--via-ir','--dump-parallel','--parallel-workers','4']):
            bad=run([axc,str(source),*args]);assert bad.returncode!=0 and bad.stderr
    print('PASS outlined loops across worker counts, full output oracle, serial dependency and trap cases')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('axc')
    parser.add_argument('linker')
    parser.add_argument('--sanitized',action='store_true')
    args=parser.parse_args()
    main(args.axc,args.linker,args.sanitized)
