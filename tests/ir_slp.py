"""Check opt-in LLVM SLP: full outputs, dependences, traps and launcher."""
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'bench'))
from boundary_bench import CASES, source, expected, parse_output
from ir_simd import verify as verify_simd
from parallel_generated import run as verify_parallel

GRAPH = ['--via-ir', '--ir-cprop', '--ir-dse']
FLAG = '--ir-slp'


def verify(compiler):
    with TemporaryDirectory(prefix='axiom-slp-') as tmp:
        work = Path(tmp)
        path, binary = work/'case.ax', work/'program'
        path.write_text(source(32, 3))

        def compile(*flags, status=0):
            result = subprocess.run([compiler, path, *flags], cwd=work, capture_output=True, timeout=40)
            assert result.returncode == status, (flags, result.returncode, result.stderr)
            return result

        for flags in (['-O3'], ['-O0', '--via-ir'], ['-O1', '--via-ir'],
                      ['-O2', '--via-ir', '--check'], ['-O2', '--via-ir', '--dump-ir']):
            failure = compile(*flags, FLAG, status=1)
            assert b'--ir-slp requires' in failure.stderr and not failure.stdout, failure.stderr
        assert not (work/'a.out').exists()
        failure = compile('-O3', *GRAPH, FLAG, FLAG, status=1)
        assert b'--ir-slp' in failure.stderr and not failure.stdout
        for level in ('-O2','-O3'):
            for emit in ('--emit-llvm', '--emit-asm'):
                assert compile(level, *GRAPH, FLAG, emit).stdout
        path.write_text(source(32, 2048))
        # Deliberately use a fixed target so tests run on AVX2-capable and
        # non-AVX2 hosts alike (assembly is inspected, not executed).
        baseline = compile('-O3', '-mavx2', '--unchecked', *GRAPH, '--emit-asm').stdout
        vectorized = compile('-O3', '-mavx2', '--unchecked', *GRAPH, FLAG, '--emit-asm').stdout
        assert re.search(rb'\bvaddpd\b', vectorized), vectorized[:1000]
        assert vectorized != baseline
        for n, _ in CASES:
            path.write_text(source(n, 3))
            for level in ('-O2', '-O3'):
                for extra in ([], ['--unchecked']):
                    compile(level, *GRAPH, FLAG, *extra, '-o', binary)
                    run = subprocess.run([binary], capture_output=True, check=True, timeout=40)
                    assert not run.stderr
                    parse_output(run.stdout, expected(n, 3))
        for policy in ([], ['--ir-unroll=none'], ['--ir-unroll=late']):
            path.write_text(source(33, 4))
            compile('-O3', *GRAPH, FLAG, *policy, '-o', binary)
            run = subprocess.run([binary], capture_output=True, check=True, timeout=40)
            assert not run.stderr
            parse_output(run.stdout, expected(33, 4))
            path.write_text((ROOT/'tests/lit/regress/bug001.ax').read_text())
            compile('-O3', *GRAPH, FLAG, *policy, '-o', binary)
            run = subprocess.run([binary], capture_output=True, check=True, timeout=40)
            assert run.stdout == b'1\n' and not run.stderr
            path.write_text('fn main()->i64 {let x = -0.0; print(x); return 0;}')
            compile('-O3', *GRAPH, FLAG, *policy, '-o', binary)
            run = subprocess.run([binary], capture_output=True, check=True, timeout=40)
            assert run.stdout == b'-0\n' and not run.stderr
            path.write_text('fn main()->i64 {let mut a:[f64;3]; for i in 0..4 {a[i]=i as f64;} return 0;}')
            compile('-O3', *GRAPH, '-o', binary)
            ref = subprocess.run([binary], capture_output=True, timeout=40)
            compile('-O3', *GRAPH, FLAG, *policy, '-o', binary)
            got = subprocess.run([binary], capture_output=True, timeout=40)
            assert ref.returncode != 0 and (got.returncode, got.stdout, got.stderr) == (ref.returncode, ref.stdout, ref.stderr)
        path.write_text(source(33, 2))
        env = dict(os.environ, AXIOM_AXC=str(compiler), TMPDIR=tmp)
        def launch(*args, status=0):
            run = subprocess.run([ROOT/'axiom', *args], cwd=work, env=env,
                                 capture_output=True, timeout=40)
            assert run.returncode == status, (args, run.stderr)
            return run
        launch('run', path, FLAG, status=2)
        launch('check', path, FLAG, status=2)
        launch('graph', path, FLAG, status=2)
        for level in ('-O0','-O1'):
            launch('run', path, '--via-ir', level, FLAG, status=2)
        launch('run', path, '--via-ir', FLAG, FLAG, status=2)
        for policy in ([], ['--ir-unroll=none'], ['--ir-unroll=late']):
            run = launch('run', path, '-O3', *GRAPH, FLAG, *policy)
            parse_output(run.stdout, expected(33, 2))
        assert launch('ir', path, *GRAPH, FLAG).stdout
        assert launch('asm', path, *GRAPH, FLAG).stdout
        assert not list(work.glob('axiom.*'))
        # Reuse the unchanged numerical and parallel oracle fixtures. Only
        # optimized graph invocations receive the extra LLVM tuning flag;
        # accepted direct and O0 comparators retain their original behavior.
        wrapper = work/'slp-compiler'
        wrapper.write_text('#!/bin/bash\n'
                           'graph=0; level=0\n'
                           'for arg in "$@"; do\n'
                           '  case "$arg" in --via-ir) graph=1;; -O[0-3]) level=${arg#-O};; esac\n'
                           'done\n'
                           'if [[ $graph == 1 && $level -ge 2 ]]; then set -- "$@" --ir-slp; fi\n'
                           f'exec {shlex.quote(str(compiler))} "$@"\n')
        wrapper.chmod(0o700)
        verify_simd(wrapper, ROOT/'tests/lit/ir/simd_tails.ax')
        records = verify_parallel(wrapper)
        assert len(records) == 56
        print(f"PASS {len(records)} distinct existing generated parallel oracles with explicit SLP")
    print('PASS explicit SLP numerical cases, strict FP, traps, SIMD dependence oracles, parallel and launcher')


if __name__ == '__main__':
    verify(Path(sys.argv[1]).resolve())
