"""Compare complete object streams with the same compilation to a regular file."""
from pathlib import Path
import subprocess
import sys
import tempfile

compiler = Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory(prefix='axiom object pipe ') as tmp:
    work = Path(tmp)
    source = work/'source.ax'
    source.write_text('fn main()->i64 { let mut a:[f64;4]; for i in 0..4 { a[i]=i as f64; } print(a[3]); return 0; }\n')
    for opt in ('-O0', '-O3'):
        for route in ((), ('--via-ir',)):
            cmd = [compiler, source, opt, *route, '-c']
            named = work/'reference.o'
            subprocess.run([*cmd, '-o', named], check=True, capture_output=True, timeout=15)
            expected = named.read_bytes()
            assert expected.startswith(b'\x7fELF')
            pipe = subprocess.run([*cmd, '-o', '-'], capture_output=True, timeout=15)
            assert pipe.returncode == 0 and not pipe.stderr, (opt, route, pipe.returncode, len(pipe.stdout), pipe.stderr)
            assert pipe.stdout == expected, (opt, route, len(pipe.stdout), len(expected))
            ordinary = work/'stdout.o'
            with ordinary.open('wb') as f:
                r = subprocess.run([*cmd, '-o', '-'], stdout=f, stderr=subprocess.PIPE, timeout=15)
            assert r.returncode == 0 and not r.stderr and ordinary.read_bytes() == expected
            # POSIX append-mode pwrite can append header patches instead of
            # overwriting the intended offset. A positioned stream must also
            # leave existing bytes intact.
            for access in ('ab', 'r+b'):
                output = work/'prefixed.o'
                prefix = b'object stream prefix\n'
                output.write_bytes(prefix)
                with output.open(access) as f:
                    f.seek(0, 2)
                    r = subprocess.run([*cmd, '-o', '-'], stdout=f, stderr=subprocess.PIPE, timeout=15)
                assert r.returncode == 0 and not r.stderr
                assert output.read_bytes() == prefix + expected, (opt, route, access)
    with open('/dev/full', 'wb') as f:
        r = subprocess.run([compiler, source, '-c', '-o', '-'], stdout=f, stderr=subprocess.PIPE, timeout=15)
    assert r.returncode == 1 and b'cannot write output' in r.stderr
print('Object pipe: direct and graph O0/O3 ELF streams match named/seekable/append/positioned output; ENOSPC is diagnosed PASS')
