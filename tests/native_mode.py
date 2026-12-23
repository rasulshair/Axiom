"""A native replacement must not make an existing private program public."""
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile


compiler = Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory(prefix='axiom-native-mode-') as directory:
    root = Path(directory)
    source = root / 'input.ax'
    source.write_text('fn main() -> i64 { print(42); return 0; }\n')
    output = root / 'program with spaces'
    for flags in ((), ('--via-ir',)):
        for mask in (0o022, 0o077):
            def compile_program(path):
                subprocess.run([compiler, source, *flags, '-o', path],
                               check=True, capture_output=True, timeout=20,
                               umask=mask)
                return stat.S_IMODE(path.stat().st_mode)

            # Compare with the linker's actual fresh output under this umask,
            # rather than assuming that all supported linkers select 0755.
            fresh = root / 'fresh'
            fresh.unlink(missing_ok=True)
            fresh_mode = compile_program(fresh)
            assert fresh_mode & stat.S_IXUSR, 'new executable not runnable by owner'
            for old_mode in (0o700, 0o600, 0o750, 0o640, 0o755, 0o711):
                output.unlink(missing_ok=True)
                output.write_text('previous content')
                output.chmod(old_mode)
                actual = compile_program(output)
                expected = fresh_mode & (0o700 | (old_mode & 0o077))
                assert actual == expected, (flags, oct(mask), oct(old_mode),
                                             oct(actual), oct(expected))
                result = subprocess.run([output], check=True, capture_output=True,
                                        text=True, timeout=10)
                assert result.stdout == '42\n' and not result.stderr
                print(f'{flags or ("direct",)} umask={mask:03o} previous={old_mode:03o} '
                      f'fresh={fresh_mode:03o} replacement={actual:03o} PASS')
            # A symlink is replaced as a path, never used as a permission
            # template and never followed to the unrelated target.
            target = root / 'target'
            target.write_text('unrelated')
            target.chmod(0o600)
            output.unlink()
            output.symlink_to(target)
            assert compile_program(output) == fresh_mode
            assert not output.is_symlink() and target.read_text() == 'unrelated'
            assert stat.S_IMODE(target.stat().st_mode) == 0o600
            assert not list(root.glob('.axiom-link-*'))
print('Native executable mode, umask, graph/direct routes and replacement PASS')
