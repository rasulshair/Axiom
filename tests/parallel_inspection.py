"""Read-only graph-pass proof diagnostics and native comparison, with no output mutation."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT=Path(__file__).resolve().parents[1]
RAW='parallel analysis (inspection only; no code generation)\n'
PASS_HEADER='parallel analysis (inspection only; no code generation; graph passes: cprop,dse)\n'
BOUNDS='serial: unproved fixed-shape bounds or same-index access'
ALIAS='serial: array ownership or read/write independence unproved'

def call(args,**kwargs):
    return subprocess.run(args,text=True,capture_output=True,timeout=60,**kwargs)

def run(binary):
    binary=str(Path(binary).resolve())
    env=dict(os.environ,AXIOM_AXC=binary)
    with tempfile.TemporaryDirectory(prefix='parallel inspection ') as d:
        path=Path(d); source=path/'input with spaces.ax'; sentinel=path/'keep'
        sentinel.write_text('unchanged\n')
        text=(ROOT/'examples/inspection/parallel_bound.ax').read_text()
        answer=(ROOT/'examples/inspection/parallel_bound.out').read_text()
        source.write_text(text)
        def inspect(*flags):
            out=call([binary,source,'--dump-parallel',*flags,'-o',sentinel],check=True)
            assert not out.stderr and sentinel.read_text()=='unchanged\n'
            launch=call([ROOT/'axiom','parallel',source,*flags],env=env,check=True)
            assert launch.stdout==out.stdout and not launch.stderr
            assert set(path.iterdir())=={source,sentinel}, 'inspection created a file'
            return out.stdout
        expected='fn main @4:7 bb1: candidate, 17 elements; 0 read arrays, 1 write arrays\n'
        assert inspect()==RAW+'fn main @4:7 bb1: '+BOUNDS+'\n'
        assert inspect('--ir-cprop')==PASS_HEADER.replace('cprop,dse','cprop')+expected
        assert inspect('--ir-dse')==PASS_HEADER.replace('cprop,dse','dse')+'fn main @4:7 bb1: '+BOUNDS+'\n'
        assert inspect('--ir-dse','--ir-cprop')==PASS_HEADER+expected
        for flags,enabled in [((),False),(('--ir-dse',),False),
                              (('--ir-cprop',),True),(('--ir-cprop','--ir-dse'),True)]:
            ir=call([binary,source,'--via-ir','--parallel-workers=4','-O0',*flags,'--emit-llvm'],check=True)
            assert ('call zeroext i1 @ax_team_run' in ir.stdout)==enabled
            exe=path/'native'
            call([binary,source,'--via-ir','--parallel-workers=4','-O0',*flags,'-o',exe],check=True)
            actual=call([exe],check=True)
            assert actual.stdout==answer and not actual.stderr
            exe.unlink()
        # Same pass-selected analysis must still reject a real dependence and
        # a bound that would trap: cprop is not a license to weaken checks.
        source.write_text(text.replace('a[i] = i as f64','a[i] = a[i]'))
        assert ALIAS in inspect('--ir-cprop','--ir-dse')
        source.write_text(text.replace('upper = 17','upper = 18'))
        assert BOUNDS in inspect('--ir-cprop','--ir-dse')
        # Actual trap must remain serial and match the direct route.
        direct=call([binary,source,'-O0','-o',path/'direct'],check=True)
        compiled=call([binary,source,'--via-ir','--parallel-workers=4','-O0','--ir-cprop','--ir-dse','-o',path/'candidate'],check=True)
        a=call([path/'direct']);b=call([path/'candidate'])
        assert a.returncode==b.returncode==2 and a.stdout==b.stdout=='' and a.stderr==b.stderr
        assert 'outside [0, 17)' in a.stderr
        (path/'direct').unlink();(path/'candidate').unlink()
        for invalid in ('--ir-array-rse','--ir-slp','--ir-unroll=late','--parallel-workers=4'):
            a=call([binary,source,'--dump-parallel',invalid,'-o',sentinel])
            b=call([ROOT/'axiom','parallel',source,invalid],env=env)
            assert a.returncode!=0 and b.returncode==2 and not a.stdout and not b.stdout
            assert a.stderr and b.stderr and sentinel.read_text()=='unchanged\n'
        source.write_text(text.replace('i as f64','true'))
        invalid_raw=call([binary,source,'--dump-parallel','-o',sentinel])
        invalid_pass=call([binary,source,'--dump-parallel','--ir-cprop','--ir-dse','-o',sentinel])
        launched=call([ROOT/'axiom','parallel',source,'--ir-cprop','--ir-dse'],env=env)
        assert invalid_raw.returncode == invalid_pass.returncode == launched.returncode != 0
        assert invalid_raw.stderr == invalid_pass.stderr == launched.stderr and invalid_raw.stderr
        assert not invalid_raw.stdout and not invalid_pass.stdout and not launched.stdout
        assert sentinel.read_text() == 'unchanged\n'
    print('PASS scalar-pass-selected parallel inspection, exact native outputs, checked refusals and unchanged destination')

if __name__=='__main__':
    run(sys.argv[1])
