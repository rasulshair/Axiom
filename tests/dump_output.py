"""Inspection commands must not report success when stdout cannot be written."""
from pathlib import Path
import subprocess
import sys
import tempfile

compiler = Path(sys.argv[1]).resolve()
with tempfile.TemporaryDirectory(prefix='axiom dump output ') as tmp:
    work = Path(tmp)
    source = work/'source.ax'
    source.write_text('fn main()->i64 { let mut a:[f64;4]; for i in 0..4 { a[i]=i as f64; } print(a[3]); return 0; }\n')
    modes = ('--dump-tokens', '--dump-ast', '--dump-typed', '--dump-opt',
             '--dump-ir', '--dump-liveness', '--dump-parallel')
    def run(args, **kwargs):
        return subprocess.run([compiler, *args], cwd=work, timeout=10,
                              stderr=subprocess.PIPE, **kwargs)
    for args in [(source.name, mode) for mode in modes]+[('--version',)]:
        good = run(args, stdout=subprocess.PIPE)
        assert good.returncode == 0 and good.stdout and not good.stderr, args
        with open('/dev/full', 'wb') as stream:
            bad = run(args, stdout=stream)
        assert bad.returncode == 1 and b'cannot write output' in bad.stderr, (args,bad.returncode,bad.stderr)
    # This dump exceeds typical userspace buffers, exercising a failure
    # during output as well as one detected by the final flush.
    big = work/'large.ax'
    big.write_text('fn main()->i64 {\n' + 'print(42);\n'*1024 + 'return 0; }\n')
    args = (big.name, '--dump-tokens')
    good = run(args, stdout=subprocess.PIPE)
    assert good.returncode == 0 and len(good.stdout) > 32768 and not good.stderr
    with open('/dev/full', 'wb') as stream:
        bad = run(args, stdout=stream)
    assert bad.returncode == 1 and b'cannot write output' in bad.stderr
    # --check has no stdout contract. Source diagnostics also take precedence
    # over a stream error when no successful dump is produced.
    with open('/dev/full', 'wb') as stream:
        check = run((source.name, '--check'), stdout=stream)
        assert check.returncode == 0 and not check.stderr
    invalid=work/'invalid.ax'
    invalid.write_text('fn main()->i64 { print(missing); return 0; }\n')
    with open('/dev/full','wb') as stream:
        failure=run((invalid.name,'--dump-ir'),stdout=stream)
    assert failure.returncode==1 and b'missing' in failure.stderr and b'cannot write output' not in failure.stderr
print('Inspect stdout: seven dumps, version and large output report write errors; silent check and source diagnostics retained PASS')
