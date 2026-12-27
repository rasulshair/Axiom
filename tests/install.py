"""Run the installed compiler outside the checkout after relocating its prefix."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

cmake, build = sys.argv[1:]
with tempfile.TemporaryDirectory(prefix='axiom install ') as tmp:
    work = Path(tmp)
    prefix = work / 'stage'
    subprocess.run([cmake, '--install', build, '--prefix', prefix], check=True,
                   stdout=subprocess.PIPE, cwd=work)
    moved = work / 'new home'
    prefix.rename(moved)
    axc = moved / 'bin/axc'
    example = moved / 'share/axiom/examples/fit.ax'
    expected = example.with_suffix('.out').read_bytes()

    def run(*args):
        return subprocess.check_output(args, cwd=work, timeout=40)

    if b'axc ' not in run(axc, '--version'):
        raise AssertionError('installed compiler did not identify itself')
    output = work / 'my fit'
    run(axc, example, '-O2', '-o', output)
    if run(output) != expected:
        raise AssertionError('installed fit example produced incorrect output')
    if b'define ' not in run(axc, example, '--emit-llvm'):
        raise AssertionError('installed compiler did not emit IR')
    matvec = moved / 'share/axiom/examples/matvec.ax'
    matvec_expected = matvec.with_suffix('.out').read_bytes()
    for flags in (['-O2'], ['-O3','--via-ir','--ir-slp']):
        result = work / 'my matvec'
        run(axc, matvec, *flags, '-o', result)
        if run(result) != matvec_expected:
            raise AssertionError('installed rectangular matvec example produced incorrect output')
        result.unlink()
    variance = moved / 'share/axiom/examples/variance.ax'
    result = work / 'my variance'
    run(axc, variance, '-O3', '--via-ir', '-o', result)
    if run(result) != variance.with_suffix('.out').read_bytes():
        raise AssertionError('installed variance example produced incorrect output')
    edited = work / 'edited variance.ax'
    edited.write_text(variance.read_text().replace('1000000000007.0;', '1000000000011.0;'))
    run(axc, edited, '-O2', '-o', result)
    if run(result) != b'1000000000005\n14\n':
        raise AssertionError('edited installed variance produced incorrect output')
    launcher = Path(__file__).resolve().parents[1]/'axiom'
    for flags in (['-O3'], ['-O3','--via-ir','--ir-cprop','--ir-dse']):
        execution = subprocess.run([launcher,'run',edited,*flags],cwd=axc.parent,
                                   env=dict(os.environ,AXIOM_AXC='axc'),
                                   capture_output=True,check=True,timeout=40)
        assert execution.stdout == b'1000000000005\n14\n' and not execution.stderr
    print('Relocated compiler, runtime, fit, rectangular matvec and edited variance examples PASS')
    print('Bare relative AXIOM_AXC uses relocated installed compiler PASS')
