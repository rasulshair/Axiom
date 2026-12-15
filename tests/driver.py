"""Exercise CLI modes and verify both error paths and generated artifacts."""
import os,pathlib,subprocess,sys,tempfile
axc=pathlib.Path(sys.argv[1]).resolve()
src=pathlib.Path(__file__).parents[1]/'bench/kernels/saxpy.ax'
def run(*args,status=0):
    p=subprocess.run([axc,*args],capture_output=True,text=True,timeout=40)
    if p.returncode!=status:
        raise AssertionError((args,p.returncode,p.stderr))
    return p
assert 'Usage' in run('--help').stderr
run('--invalid',status=1)
run('--check',src)
run('does-not-exist.ax',status=1)
run(src,'-o',src,status=1)
run(src,'--emit-llvm','-o',src.parent,status=1)
with tempfile.TemporaryDirectory() as td:
    out=pathlib.Path(td)/'with spaces'
    run(src,'-c','-o',out)
    assert out.read_bytes().startswith(b'\x7fELF')
    assert 'main:' in run(src,'--emit-asm','-O1').stdout
    ir=run(src,'-O3','--unchecked','-mavx2','--no-inline','--remarks','--emit-llvm','--time-passes')
    assert 'ax.kernel' in ir.stdout and 'noinline' in ir.stdout
    assert 'llvm ' in ir.stderr and 'loop-vectorize ax.kernel Vectorized' in ir.stderr
    bad=pathlib.Path(td)/'bad.ax'
    bad.write_text('@'*25)
    assert 'stopped after' in run(bad,status=1).stderr
    assert 'cannot open output' in run(src,'--emit-asm','-o',out/'x',status=1).stderr

# Run the repository launcher from outside the checkout using this build of axc.
root = pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory(prefix='axiom launcher ') as td:
    work = pathlib.Path(td)
    env = dict(os.environ, AXIOM_AXC=str(axc), TMPDIR=td)
    def launch(*args, status=0):
        p = subprocess.run([root/'axiom', *args], cwd=work, env=env, capture_output=True,
                           text=True, timeout=45)
        if p.returncode != status:
            raise AssertionError((args, p.returncode, p.stderr))
        return p
    assert 'run' in launch('--help').stdout
    launch('run', status=2)
    launch('run', 'missing.ax', status=2)
    launch('unknown', src, status=2)
    launch('check', src, '--unexpected', status=2)
    assert launch('check', src).stdout == ''
    assert 'define ' in launch('ir', src, '-O0').stdout
    assert 'main:' in launch('asm', src, '-O2').stdout
    local = work/'my data.ax'
    local.write_text((root/'examples/fit.ax').read_text())
    sentinel = work/'a.out'
    sentinel.write_text('preserve me')
    assert launch('run', local.name).stdout.splitlines() == ['2', '1', '11']
    local.write_text(local.read_text().replace('predict(samples, 5.0)', 'predict(samples, 6.0)'))
    assert launch('run', local.name, '-O0').stdout.splitlines() == ['2', '1', '13']
    local.write_text('fn main() -> i64 { return 7; }')
    launch('run', local.name, status=7)
    local.write_text('fn main() -> i64 { return true; }')
    assert 'error' in launch('run', local.name, status=1).stderr
    assert sentinel.read_text() == 'preserve me'
    assert set(work.iterdir()) == {local, sentinel}
print('Driver modes and diagnostics PASS')
