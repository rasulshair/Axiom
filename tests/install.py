"""Run the installed compiler outside the checkout after relocating its prefix."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile

cmake, build = sys.argv[1:]
build = Path(build).resolve(strict=True)
parallel_enabled = 'AX_PARALLEL_RUNTIME:BOOL=ON' in (build / 'CMakeCache.txt').read_text().splitlines()
with tempfile.TemporaryDirectory(prefix='axiom install ') as tmp:
    work = Path(tmp)
    prefix = work / 'stage'
    subprocess.run([cmake, '--install', build, '--prefix', prefix], check=True,
                   stdout=subprocess.PIPE, cwd=work)
    moved = work / 'new home'
    prefix.rename(moved)
    axc = moved / 'bin/axc'
    examples = moved / 'share/axiom/examples'
    expected_files = {'bin/axc', 'bin/libaxiom_rt.a'}
    for name in ('fit', 'matvec', 'variance'):
        expected_files.update(f'share/axiom/examples/{name}.{ext}' for ext in ('ax', 'out'))
    if parallel_enabled:
        expected_files.update(('bin/libaxiom_parallel_rt.a', 'share/axiom/examples/parallel.ax',
                               'share/axiom/examples/parallel.out'))
    actual_files = {p.relative_to(moved).as_posix() for p in moved.rglob('*') if p.is_file()}
    assert actual_files == expected_files, (
        f'installed inventory: missing {sorted(expected_files - actual_files)}, '
        f'extra {sorted(actual_files - expected_files)}')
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
    if parallel_enabled:
        parallel = examples / 'parallel.ax'
        assert parallel.with_suffix('.out').read_bytes() == b'20\n204\n'
        changed = work / 'edited parallel.ax'
        changed.write_text(parallel.read_text().replace('b[i] = 2.0;', 'b[i] = 3.0;'))
        assert changed.read_bytes() != parallel.read_bytes()
        for source, expected in ((parallel, b'20\n204\n'), (changed, b'22\n238\n')):
            for flags in (['-O3'], ['-O3','--via-ir','--parallel-workers','1'],
                          ['-O3','--via-ir','--parallel-workers','4'],
                          ['-O3','--via-ir','--parallel-workers=4']):
                run(axc, source, *flags, '-o', result)
                assert run(result) == expected, (source, flags)
            ir = run(axc, source, '-O0', '--via-ir', '--parallel-workers', '4', '--emit-llvm')
            assert b'@ax_team_run' in ir and b'ax.parallel.scaled_sum.' in ir
            serial_ir = run(axc, source, '-O0', '--via-ir', '--parallel-workers', '1', '--emit-llvm')
            assert b'@ax_team_run' not in serial_ir
            print(f'{source.name}: direct/serial/4-worker (both spellings) output {expected.decode().splitlines()}')
        print('Relocated opt-in parallel example and edited inputs PASS')
    else:
        print('Minimal installation omits parallel archive and example PASS')
    print('Relocated compiler, runtime, fit, rectangular matvec and edited variance examples PASS')
    print('Bare relative AXIOM_AXC uses relocated installed compiler PASS')
