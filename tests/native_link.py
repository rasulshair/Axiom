"""Exercise isolated native-link failures without altering the installed toolchain."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def verify(compiler):
    compiler=compiler.resolve()
    root=Path(__file__).resolve().parents[1]
    cache=(compiler.parent/'CMakeCache.txt')
    sanitized=cache.exists() and 'AX_SANITIZE:BOOL=ON' in cache.read_text()
    with tempfile.TemporaryDirectory(prefix='axiom isolated link ') as tmp:
        rootdir=Path(tmp)
        local=rootdir/'axc'
        shutil.copy2(compiler,local)
        src=rootdir/'tiny.ax'
        src.write_text('fn main()->i64 { print(42); return 0; }\n')
        out=rootdir/'existing executable ; with spaces'
        sentinel=b'keep this output\n'
        out.write_bytes(sentinel)
        env=dict(os.environ,TMPDIR=tmp)
        env.setdefault('LLVM_PROFILE_FILE',str(rootdir/'%p-%m.profraw'))
        def run(source=src,output=out,flags=(),extra=None,status=1):
            p=subprocess.run([local,source,*flags,'-o',output],env={**env,**(extra or {})},
                             cwd=rootdir,capture_output=True,text=True,timeout=45)
            if p.returncode!=status:
                raise AssertionError((p.returncode,p.stderr))
            assert not list(rootdir.glob('axiom*.o')), 'temporary object leaked'
            assert not list(rootdir.glob('.axiom-link-*')), 'temporary executable leaked'
            return p
        assert 'missing runtime next to axc' in run().stderr
        assert out.read_bytes()==sentinel
        runtime=rootdir/'libaxiom_rt.a'
        shutil.copy2(compiler.parent/runtime.name,runtime)
        # Real missing experimental runtime, while the ordinary runtime exists.
        p=run(root/'examples/parallel.ax',flags=('--via-ir','--parallel-workers','4','-O0'))
        assert 'missing experimental parallel runtime' in p.stderr
        assert out.read_bytes()==sentinel
        if not sanitized:
            assert 'cannot find C linker driver' in run(extra={'PATH':tmp}).stderr
            assert out.read_bytes()==sentinel
        # A genuine linker error previously deleted the pre-existing output.
        runtime.write_text('not a runtime archive\n')
        p=run()
        assert 'native link failed' in p.stderr
        assert out.exists() and out.read_bytes()==sentinel, 'failed native link deleted existing output'
        fresh=rootdir/'new output'
        assert 'native link failed' in run(output=fresh).stderr
        assert not fresh.exists(), 'failed native link left new output'
        shutil.copy2(compiler.parent/runtime.name,runtime)
        # No attempt to replace directories or special files.
        directory=rootdir/'not an executable';directory.mkdir()
        assert 'native output must be a regular file' in run(output=directory).stderr
        assert directory.is_dir()
        fifo=rootdir/'fifo';os.mkfifo(fifo)
        assert 'native output must be a regular file' in run(output=fifo).stderr
        assert fifo.is_fifo()
        assert 'cannot create temporary executable' in run(output=rootdir/'missing'/'program').stderr
        # Successful replacement is executable and preserves unrelated files.
        assert run(status=0).stderr==''
        p=subprocess.run([out],capture_output=True,text=True,timeout=10,check=True,env=env)
        assert p.stdout=='42\n' and not p.stderr
        # Output symlinks are replaced as paths, not followed into another file.
        target=rootdir/'unrelated';target.write_bytes(sentinel)
        alias=rootdir/'output link';alias.symlink_to(target)
        assert run(output=alias,status=0).stderr==''
        assert not alias.is_symlink() and alias.read_bytes().startswith(b'\x7fELF')
        assert target.read_bytes()==sentinel
        dangling=rootdir/'dangling';absent=rootdir/'must not be created'
        dangling.symlink_to(absent)
        assert run(output=dangling,status=0).stderr==''
        assert not dangling.is_symlink() and dangling.read_bytes().startswith(b'\x7fELF')
        assert not absent.exists()
    print('Native link failure isolation, output preservation and replacement PASS')


if __name__=='__main__':verify(Path(sys.argv[1]))
