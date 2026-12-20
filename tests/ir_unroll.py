"""Check experimental LLVM loop schedule without relaxing numerical semantics."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
# Use the same independently computed full-output oracle as the boundary study.
sys.path.insert(0, str(ROOT / 'bench'))
from boundary_bench import CASES, source, expected, parse_output

GRAPH = ['--via-ir', '--ir-cprop', '--ir-dse']
POLICIES = ('none', 'late')


def verify(compiler):
    with TemporaryDirectory(prefix='axiom-unroll-') as tmp:
        work = Path(tmp)
        path, binary = work/'case.ax', work/'program'
        path.write_text(source(33, 3))

        def compile(*flags, status=0):
            result = subprocess.run([compiler, path, *flags], cwd=work, capture_output=True, timeout=40)
            assert result.returncode == status, (flags, result.returncode, result.stderr)
            return result

        for flags in (['-O3'], ['-O0', '--via-ir'], ['-O2', '--via-ir', '--check'],
                      ['-O2', '--via-ir', '--dump-ir']):
            failure = compile(*flags, '--ir-unroll=late', status=1)
            assert b'--ir-unroll requires' in failure.stderr and not failure.stdout
        assert not (work/'a.out').exists()
        for options in (['--ir-unroll=bogus'], ['--ir-unroll=late', '--ir-unroll=none']):
            failure = compile('-O3', *GRAPH, *options, status=1)
            assert b'--ir-unroll' in failure.stderr and not failure.stdout
        for policy in POLICIES:
            flag = '--ir-unroll='+policy
            for level in ('-O1','-O2','-O3'):
                for emit in ('--emit-llvm', '--emit-asm'):
                    assert compile(level, *GRAPH, flag, emit).stdout
            # A subset includes very small, tail, vector-width and heap arrays.
            # Exercise both checked and unchecked modes; all actual values, not checksums.
            for n, _ in CASES:
                path.write_text(source(n, 3))
                for extra in ([], ['--unchecked']):
                    compile('-O3', *GRAPH, flag, *extra, '-o', binary)
                    run = subprocess.run([binary], capture_output=True, check=True, timeout=40)
                    assert not run.stderr
                    parse_output(run.stdout, expected(n, 3))
            # Strict ordered FP cancellation and signed zero, no reassociation.
            path.write_text((ROOT/'tests/lit/regress/bug001.ax').read_text())
            compile('-O3', *GRAPH, flag, '-o', binary)
            run = subprocess.run([binary], capture_output=True, check=True, timeout=40)
            assert run.stdout == b'1\n' and not run.stderr
            path.write_text('fn main()->i64 {let x = -0.0; print(x); return 0;}')
            compile('-O3', *GRAPH, flag, '-o', binary)
            run = subprocess.run([binary], capture_output=True, check=True, timeout=40)
            assert run.stdout == b'-0\n' and not run.stderr
            # Use an actual out-of-range access in a loop; preserve the default trap exactly.
            path.write_text('fn main()->i64 {let mut a:[f64;3]; for i in 0..4 {a[i]=i as f64;} return 0;}')
            compile('-O3', *GRAPH, '-o', binary)
            ref = subprocess.run([binary], capture_output=True, timeout=40)
            compile('-O3', *GRAPH, flag, '-o', binary)
            actual = subprocess.run([binary], capture_output=True, timeout=40)
            assert ref.returncode != 0 and (actual.returncode, actual.stdout, actual.stderr) == (ref.returncode, ref.stdout, ref.stderr)
        path.write_text(source(33, 2))
        env = dict(os.environ, AXIOM_AXC=str(compiler), TMPDIR=tmp)
        def launch(*args, status=0):
            run = subprocess.run([ROOT/'axiom', *args], cwd=work, env=env,
                                 capture_output=True, timeout=40)
            assert run.returncode == status, (args, run.stderr)
            return run
        launch('run', path, '--ir-unroll=late', status=2)
        launch('check', path, '--ir-unroll=late', status=2)
        launch('graph', path, '--ir-unroll=late', status=2)
        launch('run', path, '--via-ir', '-O0', '--ir-unroll=late', status=2)
        launch('run', path, '--via-ir', '--ir-unroll=nope', status=2)
        launch('run', path, '--via-ir', '--ir-unroll=none', '--ir-unroll=late', status=2)
        for policy in POLICIES:
            flag = '--ir-unroll='+policy
            run = launch('run', path, '-O3', *GRAPH, flag)
            parse_output(run.stdout, expected(33, 2))
            assert launch('ir', path, *GRAPH, flag).stdout
            assert launch('asm', path, *GRAPH, flag).stdout
        assert not list(work.glob('axiom.*'))
    print('PASS explicit unroll policies, checked and unchecked numerical cases, strict FP, trap and launcher')


if __name__ == '__main__':
    verify(Path(sys.argv[1]).resolve())
