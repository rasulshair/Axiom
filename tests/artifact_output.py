#!/usr/bin/env python3
"""Check named LLVM IR, assembly and object outputs without touching user files."""
import os
import resource
import signal
import stat
from pathlib import Path
import subprocess
import sys
import tempfile


def verify(compiler):
    compiler = compiler.resolve()
    with tempfile.TemporaryDirectory(prefix='axiom artifact ') as tmp:
        work = Path(tmp)
        source = work/'tiny.ax'
        source.write_text('fn main()->i64 { print(42); return 0; }\n')
        sentinel = b'preserve unrelated data\n'
        env = dict(os.environ)
        env.setdefault('LLVM_PROFILE_FILE', str(work/'%p-%m.profraw'))

        def limit_file_size():
            signal.signal(signal.SIGXFSZ, signal.SIG_IGN)
            resource.setrlimit(resource.RLIMIT_FSIZE, (64, 64))

        def run(flag, path, status=0, limited=False):
            # A real EFBIG exercises the write or close error path. Isolate
            # coverage output from the limit; its truncated profile must not
            # enter the ordinary instrumented test collection.
            run_env = dict(env)
            if limited:
                run_env['LLVM_PROFILE_FILE'] = str(work/'limited-%p.profraw')
            try:
                result = subprocess.run([compiler, source, flag, '-o', path],
                                        cwd=work, env=run_env, capture_output=True, timeout=5,
                                        preexec_fn=limit_file_size if limited else None)
            except subprocess.TimeoutExpired:
                raise AssertionError(f'{flag}: output blocked without a reader') from None
            assert result.returncode == status, (flag, path, result.returncode, result.stderr)
            assert not list(work.glob('.axiom-artifact-*')), 'temporary artifact leaked'
            return result

        for flag, signature in (('--emit-llvm', b'define '),
                                ('--emit-asm', b'main:'), ('-c', b'\x7fELF')):
            # Use a fresh path for each mode. The named artifact must be a
            # regular file and have the same bytes as an ordinary output.
            ordinary = work/'ordinary artifact'
            ordinary.write_bytes(sentinel)
            ordinary.chmod(0o600)
            assert not run(flag, ordinary).stderr
            assert stat.S_IMODE(ordinary.stat().st_mode) & 0o077 == 0, 'broadened output permissions'
            data = ordinary.read_bytes()
            assert signature in data and data != sentinel, flag
            ordinary.write_bytes(sentinel)
            assert b'cannot write output' in run(flag, ordinary, 1, limited=True).stderr
            assert ordinary.read_bytes() == sentinel, 'failed emission damaged output'
            fresh = work/'new artifact'
            assert b'cannot write output' in run(flag, fresh, 1, limited=True).stderr
            assert not fresh.exists(), 'failed emission left a partial new artifact'
            target = work/'unrelated'
            target.write_bytes(sentinel)
            alias = work/'output link'
            alias.symlink_to(target)
            assert not run(flag, alias).stderr
            assert not alias.is_symlink() and alias.read_bytes() == data, flag
            assert target.read_bytes() == sentinel, 'followed output symlink'
            alias.unlink()
            missing = work/'must not be created'
            alias.symlink_to(missing)
            assert not run(flag, alias).stderr
            assert not alias.is_symlink() and alias.read_bytes() == data, flag
            assert not missing.exists(), 'followed dangling output symlink'
            alias.unlink()
            fifo = work/'fifo'
            os.mkfifo(fifo)
            assert b'output must be a regular file' in run(flag, fifo, 1).stderr
            assert fifo.is_fifo()
            fifo.unlink()
            directory = work/'directory'
            directory.mkdir()
            assert b'output must be a regular file' in run(flag, directory, 1).stderr
            directory.rmdir()
            assert b'cannot open output' in run(flag, work/'missing'/ordinary.name, 1).stderr
            source_link = work/'source alias'
            source_link.symlink_to(source)
            original = source.read_bytes()
            assert b'same file' in run(flag, source_link, 1).stderr
            assert source.read_bytes() == original and source_link.is_symlink()
            source_link.unlink()
            if flag != '-c':
                # Text sent to stdout remains usable in a pipe.
                assert run(flag, '-').stdout == data, flag
        print('Named artifacts: write failure isolation, replacement, symlink and FIFO safety, stdout PASS')


if __name__ == '__main__':
    verify(Path(sys.argv[1]))
