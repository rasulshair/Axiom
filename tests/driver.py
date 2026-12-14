"""Exercise CLI modes and verify both error paths and generated artifacts."""
import pathlib,subprocess,sys,tempfile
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
print('Driver modes and diagnostics PASS')
