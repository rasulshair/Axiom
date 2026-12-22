"""The stdout route is not a pathname; preserve actual input identity checks."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

compiler = Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory(prefix='axiom stdout identity ') as tmp:
    work = Path(tmp)
    source = work/'source.ax'
    text = 'fn main()->i64 { print(42); return 0; }\n'
    source.write_text(text)
    stream_options = (('--emit-llvm',), ('--emit-llvm', '-o', '-'), ('--emit-asm',), ('--emit-asm', '-o', '-'))
    def run(*opts, status=0, **kwargs):
        p = subprocess.run([compiler, 'source.ax', *opts], cwd=work,
                           stderr=subprocess.PIPE, timeout=4, **kwargs)
        assert p.returncode == status, (opts, p.returncode, p.stderr)
        return p
    expected = [run(*opts, stdout=subprocess.PIPE).stdout for opts in stream_options]
    assert b'define ' in expected[0] and b'main:' in expected[2]
    expected_obj = work/'expected.o'
    with expected_obj.open('wb') as f:
        assert not run('-c', '-o', '-', stdout=f).stderr
    assert expected_obj.read_bytes().startswith(b'\x7fELF')

    # A literal file named "-" can exist. It must not be consulted as the
    # destination for text streams or seekable object stdout.
    dash = work/'-'
    os.link(source, dash)
    for opts, oracle in zip(stream_options, expected):
        result = run(*opts, stdout=subprocess.PIPE)
        assert result.stdout == oracle and not result.stderr, opts
    actual_obj = work/'actual.o'
    with actual_obj.open('wb') as f:
        assert not run('-c', '-o', '-', stdout=f).stderr
    assert actual_obj.read_bytes() == expected_obj.read_bytes()

    # Real stream errors must still be reported after bypassing the unrelated
    # dash pathname. /dev/full is a non-destructive Linux ENOSPC device.
    for flag in ('--emit-llvm', '--emit-asm'):
        with open('/dev/full', 'wb') as stream:
            failure = run(flag, '-o', '-', status=1, stdout=stream)
        assert b'cannot write output' in failure.stderr

    # The executable route does name a file when -o - is used. Keep all
    # real path-identity protections, even through hard links or symlinks.
    hardlink = work/'hardlink'
    os.link(source, hardlink)
    symlink = work/'symlink'
    symlink.symlink_to(source)
    for flag in ((), ('--emit-llvm',), ('--emit-asm',), ('-c',)):
        for alias in (hardlink, symlink):
            result = run(*flag, '-o', alias, status=1, stdout=subprocess.PIPE)
            assert b'same file' in result.stderr and not result.stdout
    assert b'same file' in run('-o', '-', status=1, stdout=subprocess.PIPE).stderr
    assert source.read_text() == dash.read_text() == hardlink.read_text() == symlink.read_text() == text
print('Stdout identity: text and seekable object streams ignore a literal dash, named input aliases remain protected PASS')
