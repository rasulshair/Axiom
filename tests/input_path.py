"""Bounded isolated check of the raw compiler's source path contract."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

compiler = Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory(prefix='axiom source ') as tmp:
    work = Path(tmp)
    source = work/'valid source.ax'
    # Cross the buffer boundary and ensure a nontrivial final program is read.
    text = '//'+('x'*33000)+'\nfn main()->i64 { print(42); return 0; }\n'
    source.write_text(text)
    alias = work/'alias.ax'
    alias.symlink_to(source)
    directory = work/'directory'
    directory.mkdir()
    fifo = work/'no writer'
    os.mkfifo(fifo)
    fifo_alias = work/'fifo link'
    fifo_alias.symlink_to(fifo)
    out = work/'existing.ll'
    expected = b'unrelated data\n'
    out.write_bytes(expected)

    for path in (source, alias):
        p = subprocess.run([compiler, path, '--check'], capture_output=True, timeout=3)
        assert p.returncode == 0 and not p.stdout and not p.stderr, path
        exe = work/'compiled'
        p = subprocess.run([compiler, path, '-o', exe], capture_output=True, timeout=5)
        assert p.returncode == 0 and not p.stdout and not p.stderr, (path, p.stderr)
        p = subprocess.run([exe], capture_output=True, timeout=3)
        assert p.returncode == 0 and p.stdout == b'42\n' and not p.stderr, path
    for path in (fifo, fifo_alias, directory):
        for opts in (('--check',), ('--dump-ast',), ('--emit-llvm', '-o', out)):
            try:
                p = subprocess.run([compiler, path, *opts], capture_output=True, timeout=3)
            except subprocess.TimeoutExpired:
                raise AssertionError(f'compiler blocked on nonregular source: {path.name}') from None
            assert p.returncode == 1 and b'input must be a regular file' in p.stderr and not p.stdout, (path.name, opts, p.stderr)
            assert out.read_bytes() == expected
    for missing in (work/'missing.ax', work/'missing link'):
        if 'link' in missing.name:
            missing.symlink_to(work/'absent source.ax')
        p = subprocess.run([compiler, missing, '--check'], capture_output=True, timeout=3)
        assert p.returncode == 1 and b'cannot read' in p.stderr and not p.stdout
    assert source.read_text() == text and fifo.is_fifo() and fifo_alias.is_symlink()
print('Source input: ordinary and symlinked files pass; special and missing paths fail without emission PASS')
