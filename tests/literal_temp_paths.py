"""Literal parent paths survive temporary-name creation in every output mode."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

compiler = Path(sys.argv[1]).resolve()
def sha(data):
    return hashlib.sha256(data).hexdigest()

def run(args, env):
    return subprocess.run(args, env=env, cwd=root, capture_output=True, timeout=40)

failed = []
with tempfile.TemporaryDirectory(prefix='axiom-paths-') as directory:
    root = Path(directory)
    source = root / 'input.ax'
    source.write_text('fn main() -> i64 { print(42); return 0; }\n')
    for route in ((), ('--via-ir',)):
        for mode, suffix in (((), 'native'), (('--emit-llvm',), 'll'),
                             (('--emit-asm',), 's'), (('-c',), 'o')):
            reference = root / ('reference.' + suffix)
            plain = run([compiler, source.name, *route, *mode, '-o', reference], os.environ)
            assert plain.returncode == 0, plain.stderr.decode()
            reference_hash = sha(reference.read_bytes())
            for scenario, parent_name, temp_name in (
                ('output-only', '100% ready', 'ordinary temp'),
                ('temp-only', 'ordinary output', 'literal%%'),
                ('combined', 'space and $; %', 'temp% directory'),
                ('control', 'space and $;', 'plain temp'),
            ):
                parent = root / parent_name
                parent.mkdir(exist_ok=True)
                temp = root / temp_name
                temp.mkdir(exist_ok=True)
                output = parent / ('result.' + suffix)
                output.write_bytes(b'previous file')
                output.chmod(0o700 if not mode else 0o600)
                env = dict(os.environ, TMPDIR=str(temp))
                result = run([compiler, source.name, *route, *mode, '-o', output], env)
                data = output.read_bytes() if output.is_file() else b''
                actual_mode = output.stat().st_mode & 0o777 if output.is_file() else None
                clean = (sorted(p.name for p in parent.iterdir()) == [output.name] and
                         not list(temp.iterdir()))
                native = None
                if not mode and result.returncode == 0:
                    executed = run([output], env)
                    native = dict(status=executed.returncode, stdout=executed.stdout.decode(),
                                  stderr=executed.stderr.decode())
                row = dict(route='graph' if route else 'direct', mode=suffix, scenario=scenario,
                           returncode=result.returncode, stdout=result.stdout.decode(),
                           stderr=result.stderr.decode().replace(str(root), '<work>'),
                           sha256=sha(data), reference_sha256=reference_hash,
                           permissions=actual_mode, cleaned=clean, native=native)
                print(json.dumps(row, sort_keys=True), flush=True)
                expected_native = dict(status=0, stdout='42\n', stderr='') if not mode else None
                if not (result.returncode == 0 and not result.stdout and not result.stderr
                        and row['sha256'] == reference_hash and actual_mode is not None
                        and not actual_mode & 0o077 and clean and native == expected_native):
                    failed.append((row['route'],suffix,scenario))
                output.unlink(missing_ok=True)
assert not failed, failed
