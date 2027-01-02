"""Exercise CLI modes and verify both error paths and generated artifacts."""
import json,os,pathlib,subprocess,sys,tempfile
from launcher_path import check as check_launcher_paths
from launcher_targets import verify as check_launcher_targets
from native_link import verify as verify_native_link
axc=pathlib.Path(sys.argv[1]).resolve()
src=pathlib.Path(__file__).parents[1]/'bench/kernels/saxpy.ax'
def run(*args, status=0, **options):
    p=subprocess.run([axc,*args],capture_output=True,text=True,timeout=40,**options)
    if p.returncode!=status:
        raise AssertionError((args,p.returncode,p.stderr))
    return p
assert 'Usage' in run('--help').stderr
run('--invalid',status=1)
for flags in ([], ['--via-ir', '--check'], ['--dump-liveness']):
    for option in ('--ir-dse', '--ir-cprop'):
        failure = run(src, option, *flags, status=1)
        assert option + ' requires' in failure.stderr and not failure.stdout
run('--check',src)
run('does-not-exist.ax',status=1)
run(src,'-o',src,status=1)
run(src,'--emit-llvm','-o',src.parent,status=1)
with tempfile.TemporaryDirectory() as td:
    out=pathlib.Path(td)/'with spaces'
    run(src,'-c','-o',out)
    assert out.read_bytes().startswith(b'\x7fELF')
    assert 'main:' in run(src,'--emit-asm','-O1').stdout
    ir=run(src,'-O3','--unchecked','-mavx2','--no-inline','--remarks','--emit-llvm','--time-passes')
    assert 'ax.kernel' in ir.stdout and 'noinline' in ir.stdout
    assert 'llvm ' in ir.stderr and 'loop-vectorize ax.kernel Vectorized' in ir.stderr
    bad=pathlib.Path(td)/'bad.ax'
    bad.write_text('@'*25)
    assert 'stopped after' in run(bad,status=1).stderr
    assert 'cannot open output' in run(src,'--emit-asm','-o',out/'x',status=1).stderr

# Run the repository launcher from outside the checkout using this build of axc.
root = pathlib.Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as profiles, tempfile.TemporaryDirectory(prefix='axiom launcher ') as td:
    work = pathlib.Path(td)
    env = dict(os.environ, AXIOM_AXC=str(axc), TMPDIR=td)
    # Direct coverage-preset runs otherwise create default.profraw in the
    # directory whose contents we check. Preserve coverage.sh's explicit path.
    env.setdefault('LLVM_PROFILE_FILE', str(pathlib.Path(profiles) / '%p-%m.profraw'))
    def launch(*args, status=0):
        p = subprocess.run([root/'axiom', *args], cwd=work, env=env, capture_output=True,
                           text=True, timeout=45)
        if p.returncode != status:
            raise AssertionError((args, p.returncode, p.stderr))
        return p
    assert 'run' in launch('--help').stdout
    launch('run', status=2)
    launch('run', 'missing.ax', status=2)
    launch('unknown', src, status=2)
    launch('check', src, '--unexpected', status=2)
    assert launch('check', src).stdout == ''
    assert 'define ' in launch('ir', src, '-O0').stdout
    assert 'main:' in launch('asm', src, '-O2').stdout
    # The quick-start launcher must expose location-aware diagnostics without
    # polluting emitted code or needing a separate test-enabled build.
    for mode in ('ir', 'asm'):
        for route in ((), ('--via-ir',)):
            plain = launch(mode, src, '-O3', *route)
            located = launch(mode, src, '-O3', *route, '--remarks')
            assert located.stdout == plain.stdout and not plain.stderr
            assert '[source saxpy.ax:' in located.stderr
        for opts in ((), ('-O1',)):
            plain = launch(mode, src, *opts)
            located = launch(mode, src, '--remarks', *opts)
            assert located.stdout == plain.stdout
        launch(mode, src, '--remarks', '-O0', status=2)
        launch(mode, src, '--remarks', '--remarks', status=2)
    # All compatible inspection switches are parsed together. A path with
    # spaces is passed as one argument and retained in the remark location.
    saxpy_copy = work / 'saxpy with spaces.ax'
    saxpy_copy.write_text(src.read_text())
    opts = ('-O3', '--via-ir', '--ir-cprop', '--ir-dse',
            '--parallel-workers=1', '--ir-unroll=late', '--ir-slp')
    plain = launch('ir', saxpy_copy.name, *opts)
    located = launch('ir', saxpy_copy.name, '--remarks', *opts)
    assert located.stdout == plain.stdout and '[source saxpy with spaces.ax:' in located.stderr
    saxpy_copy.unlink()
    for mode in ('run', 'check', 'graph', 'live', 'parallel'):
        failure = launch(mode, src, '--remarks', status=2)
        assert '--remarks requires ir or asm' in failure.stderr and not failure.stdout
    # The opt-in proof must be inspectable from the first-run launcher,
    # including an edited counterexample and all compatible graph options.
    control = work / 'initialization control.ax'
    control.write_text((root/'tests/lit/ir/initialize.ax').read_text())
    original=launch('graph',control.name).stdout
    proven=launch('graph',control.name,'--ir-array-rse').stdout
    assert original.count('array_store ') == 2 and proven.count('array_store ') == 1
    assert original.count('check_index ') == proven.count('check_index ')
    assert launch('run',control.name,'--via-ir','--ir-array-rse','-O3').stdout == '64\n'
    compatible=('-O3','--via-ir','--ir-cprop','--ir-dse','--ir-array-rse','--ir-unroll=late','--ir-slp','--remarks')
    assert 'define ' in launch('ir',control.name,*compatible).stdout
    assert 'main:' in launch('asm',control.name,'--via-ir','--ir-array-rse').stdout
    control.write_text(control.read_text().replace('= 13.0;', '= 14.0;'))
    assert launch('graph',control.name,'--ir-array-rse').stdout.count('array_store ') == 2
    assert launch('run',control.name,'--via-ir','--ir-array-rse').stdout == '65\n'
    for mode in ('run','ir','asm','check','live','parallel'):
        launch(mode,control.name,'--ir-array-rse',status=2)
    launch('graph',control.name,'--ir-array-rse','--ir-array-rse',status=2)
    invalid=launch('run',control.name,'--ir-array-rse','--via-ir','--parallel-workers=1',status=2)
    assert 'cannot be combined' in invalid.stderr
    control.unlink()
    mean = root / 'examples' / 'mean.ax'
    expected = mean.with_suffix('.out').read_text()
    assert launch('run', mean, '--via-ir').stdout == expected
    assert launch('run', mean, '-O3', '--via-ir').stdout == expected
    assert 'print %' in launch('graph', mean).stdout
    constant = work / 'constant.ax'
    constant.write_text('fn main()->i64 {let mut x=3; print(x); return 0;}')
    assert ' = load ' in launch('graph', constant).stdout
    assert ' = load ' not in launch('graph', constant, '--ir-cprop').stdout
    assert launch('run', constant, '--ir-dse', '--via-ir', '-O0', '--ir-cprop').stdout == '3\n'
    launch('run', constant, '--ir-cprop', status=2)
    launch('graph', constant, '--ir-cprop', '--ir-cprop', status=2)
    launch('check', constant, '--ir-dse', status=2)
    launch('live', constant, '--ir-cprop', status=2)
    constant.unlink()
    flow = root / 'tests/lit/ir/liveness.ax'
    assert 'dead stores={%12}' in launch('live', flow).stdout
    launch('live', flow, '--via-ir', status=2)
    launch('live', flow, '-O2', status=2)
    assert 'call void @ax_print_f64' in launch('ir', mean, '--via-ir', '-O0').stdout
    assert 'ax_print_i64' in launch('asm', mean, '-O3', '--via-ir').stdout
    for options in [('--via-ir', '--via-ir'), ('-O1', '-O0'), ('--via-ir', '--unchecked')]:
        launch('run', mean, *options, status=2)
    launch('graph', mean, '-O1', status=2)
    launch('check', mean, '--via-ir', status=2)
    reference = root / 'tests/lit/ir/array.ax'
    assert launch('run', reference, '--via-ir', '--ir-dse', '--ir-cprop').stdout == '8\n'
    assert launch('run', reference).stdout == '8\n'
    assert not list(work.glob('axiom.*'))
    local = work/'my data.ax'
    local.write_text((root/'examples/fit.ax').read_text())
    sentinel = work/'a.out'
    sentinel.write_text('preserve me')

    # An empty quoted output (e.g. an unset shell variable) is distinct from
    # omitting -o. Neither executable nor object mode may use a fallback here.
    def direct(*args, status=1):
        return run(*args, status=status, cwd=work, env=env)

    obj = work/'a.o'
    obj.write_text('existing object')
    for flags in ([], ['-c'], ['--emit-llvm'], ['--emit-asm']):
        failed = direct(local, *flags, '-o', '')
        assert 'expected a nonempty path after -o' in failed.stderr and not failed.stdout
    assert 'expected a nonempty path after -o' in direct(local, '-o').stderr
    assert sentinel.read_text() == 'preserve me' and obj.read_text() == 'existing object'
    obj.unlink()
    alias = work/'source link'
    alias.symlink_to(local)
    assert 'same file' in direct(local, '-o', alias).stderr
    alias.unlink()
    # Read-only operations have no implicit executable output to protect.
    sentinel.write_bytes(local.read_bytes())
    assert direct('a.out', '--check', status=0).stdout == ''
    assert direct('a.out', '--dump-typed', status=0).stdout
    assert 'same file' in direct('a.out').stderr
    assert sentinel.read_bytes() == local.read_bytes()
    sentinel.write_text('preserve me')
    assert launch('run', local.name).stdout.splitlines() == ['2', '1', '11']
    local.write_text(local.read_text().replace('predict(samples, 5.0)', 'predict(samples, 6.0)'))
    assert launch('run', local.name, '-O0').stdout.splitlines() == ['2', '1', '13']
    local.write_text(local.read_text().replace('samples: [f64; 5]', 'samples: [f64; 6]'))
    shape = launch('check', local.name, status=1)
    assert 'expected [f64; 5], got [f64; 6]' in shape.stderr
    assert 'predict(samples, 6.0)' in shape.stderr and '^' in shape.stderr
    local.write_text('fn main() -> i64 { return 7; }')
    launch('run', local.name, status=7)
    local.write_text('fn main() -> i64 { return true; }')
    assert 'error' in launch('run', local.name, status=1).stderr
    assert sentinel.read_text() == 'preserve me'
    assert set(work.iterdir()) == {local, sentinel}
# An explicit bare relative compiler filename is a path, not a PATH lookup.
launcher_paths = check_launcher_paths(axc)
assert all(row['passed'] for row in launcher_paths['observations']), launcher_paths
print(json.dumps(dict(kind='launcher-path',**launcher_paths)))
check_launcher_targets(axc)
print('Driver modes and diagnostics PASS')

verify_native_link(axc)

# Treat the exit status, source coordinate and message as part of the runtime
# diagnostic. A signal or sanitizer abort must never count as the expected trap.
with tempfile.TemporaryDirectory() as td:
    program = pathlib.Path(td) / 'trap.ax'
    binary = pathlib.Path(td) / 'trap'
    for expr, column, diagnostic in [
        ('a[0, 3]', 23, 'index 3 outside [0, 3)'),
        ('a[1, -1]', 23, 'index -1 outside [0, 3)'),
        ('a[2, 0]', 20, 'index 2 outside [0, 2)'),
        ('a[-1, 0]', 20, 'index -1 outside [0, 2)'),
        ('-9223372036854775808 % -1', 39, 'invalid i64 division'),
        ('5 % 0', 20, 'invalid i64 division'),
    ]:
        # Both invalid columns would address a valid element after flattening.
        # Keeping the binding unused also exercises side-effect analysis.
        program.write_text('fn main() -> i64 {\n    let a: [f64; 2, 3];\n'
                           f'    let unused = {expr};\n    return 0;\n}}\n')
        for level in ('-O0', '-O3'):
            run(program, level, '-o', binary)
            result = subprocess.run([binary], capture_output=True, text=True, timeout=10)
            expected = (2, '', f'axiom:3:{column}: {diagnostic}\n')
            observed = (result.returncode, result.stdout, result.stderr)
            if observed != expected:
                raise AssertionError((expr, level, expected, observed))
        print('Checked trap', expr, 'PASS')
