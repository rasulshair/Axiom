"""Exercise the user-facing read-only plan and compare native outputs."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def invoke(args, **kwargs):
    return subprocess.run(args, text=True, capture_output=True, timeout=60, **kwargs)


def main(binary):
    binary = str(Path(binary).resolve())
    with tempfile.TemporaryDirectory(prefix='parallel plan ') as folder:
        folder = Path(folder)
        source = folder / 'input with spaces.ax'
        source.write_text((ROOT / 'examples/parallel.ax').read_text())
        sentinel = folder/'keep'
        sentinel.write_text('unchanged\n')
        result = invoke([binary, str(source), '--dump-parallel', '-o', str(sentinel)],check=True)
        assert not result.stderr and sentinel.read_text() == 'unchanged\n'
        assert 'inspection only; no code generation' in result.stdout
        assert 'fn scaled_sum @2:9 bb1: candidate, 17 elements; 2 read arrays, 1 write arrays' in result.stdout
        assert 'fn total @9:9 bb1: serial: operation outside independent arithmetic subset' in result.stdout
        assert 'fn main @19:9 bb1: candidate, 17 elements; 0 read arrays, 2 write arrays' in result.stdout
        env = dict(os.environ, AXIOM_AXC=binary)
        launch = invoke([str(ROOT/'axiom'), 'parallel', str(source)], env=env,check=True)
        assert launch.stdout == result.stdout and not launch.stderr
        for flag in ('--via-ir','--ir-array-rse','-O3'):
            invalid=invoke([str(ROOT/'axiom'),'parallel',str(source),flag],env=env)
            assert invalid.returncode == 2 and not invalid.stdout and invalid.stderr
        for value in ('2.0','3.0'):
            text=(ROOT/'examples/parallel.ax').read_text().replace('b[i] = 2.0;',f'b[i] = {value};')
            source.write_text(text)
            expected='20\n204\n' if value=='2.0' else '22\n238\n'
            for mode in ([],['--via-ir'],['--via-ir','--ir-cprop','--ir-dse']):
                result=invoke([str(ROOT/'axiom'),'run',str(source),'-O3',*mode],env=env,check=True)
                assert not result.stderr and result.stdout == expected, (value,mode,result)
        source.write_text('fn main()->i64{return 0;}')
        result=invoke([binary,str(source),'--dump-parallel'],check=True)
        assert 'no back-edge loops' in result.stdout and not result.stderr
        source.write_text('fn main()->i64{let a:[f64;0];return 0;}')
        result=invoke([binary,str(source),'--dump-parallel'])
        assert result.returncode == 1 and not result.stdout and 'error:' in result.stderr
        source.write_text('fn main()->i64{let a:[f64;17];let mut z:[f64;17];for i in 0..18 {z[i]=a[i];}return 0;}')
        result=invoke([binary,str(source),'--dump-parallel'],check=True)
        assert 'serial: unproved fixed-shape bounds or same-index access' in result.stdout
        source.write_text('fn main()->i64{let mut a:[f64;17];for i in 0..17 {a[i]=a[i]+1.0;}return 0;}')
        result=invoke([binary,str(source),'--dump-parallel'],check=True)
        assert 'serial: array ownership or read/write independence unproved' in result.stdout
        source.write_text('fn main()->i64{let mut a:[f64;17];for i in 0..17 {if i<5{a[i]=1.0;}}return 0;}')
        result=invoke([binary,str(source),'--dump-parallel'],check=True)
        assert 'serial: not a single canonical counted loop' in result.stdout
    print('PASS inspect-only candidate and rejection diagnostics, edited native outputs, safe output handling')
    from parallel_inspection import run
    run(binary)


if __name__ == '__main__':
    main(sys.argv[1])
