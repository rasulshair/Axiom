"""Target flags on the first-run launcher must reach the same compiler modes."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
TARGETS = ('-mavx2', '-march=native')


def verify(compiler, root=ROOT):
    launcher = root/'axiom'
    source = root/'bench/kernels/saxpy.ax'
    profile = os.environ.get('LLVM_PROFILE_FILE')
    with tempfile.TemporaryDirectory(prefix='axiom target check ') as tmp:
        work = Path(tmp)
        copied = work/'saxpy with spaces.ax'
        copied.write_bytes(source.read_bytes())
        env = dict(os.environ, AXIOM_AXC=str(compiler), TMPDIR=tmp)
        if not profile:
            env['LLVM_PROFILE_FILE'] = str(work/'%p-%m.profraw')

        def launch(mode, *args, status=0, path=copied):
            p = subprocess.run([launcher,mode,path.name,*args], cwd=work, env=env,
                               capture_output=True, text=True, timeout=60)
            if p.returncode != status:
                raise AssertionError((mode,args,status,p.returncode,p.stderr))
            return p

        def raw(*args, path=copied):
            return subprocess.run([compiler,str(path),*args], cwd=work, env=env,
                                  check=True, capture_output=True, text=True, timeout=60)

        for mode,emit in (('ir','--emit-llvm'),('asm','--emit-asm')):
            for route in ((),('--via-ir','--ir-cprop','--ir-dse')):
                for target in TARGETS:
                    flags = ('-O3',*route,target,'--remarks')
                    observed = launch(mode,*flags)
                    reference = raw(*flags,emit)
                    assert (observed.stdout,observed.stderr) == (reference.stdout,reference.stderr), (mode,flags)
                    assert observed.stdout
            # Omitted target still asks for the portable compiler default.
            observed = launch(mode,'-O2')
            reference = raw('-O2',emit)
            assert (observed.stdout,observed.stderr) == (reference.stdout,reference.stderr)

        # All compatible switches, including both remarks and one explicit
        # target, must fit without an arbitrary argument-count rejection.
        control = work/'initialization.ax'
        control.write_bytes((root/'tests/lit/ir/initialize.ax').read_bytes())
        flags = ('-O3','--via-ir','--ir-cprop','--ir-dse','--ir-array-rse',
                 '--ir-unroll=late','--ir-slp','--remarks','-mavx2')
        observed = launch('ir',*flags,path=control)
        reference = raw(*flags,'--emit-llvm',path=control)
        assert (observed.stdout,observed.stderr) == (reference.stdout,reference.stderr)

        fit = work/'editable fit.ax'
        fit.write_bytes((root/'examples/fit.ax').read_bytes())
        assert launch('run','-march=native',path=fit).stdout == '2\n1\n11\n'
        fit.write_text(fit.read_text().replace('predict(samples, 5.0)','predict(samples, 6.0)'))
        assert launch('run','-march=native','-O3','--via-ir',path=fit).stdout == '2\n1\n13\n'

        # Never silently ignore a target on read-only commands or combine
        # target options within the launcher. Check both conflicting orders.
        for mode in ('check','graph','live','parallel'):
            for target in TARGETS:
                p=launch(mode,target,status=2)
                assert p.stderr==f'axiom: {target} requires run, ir or asm\n' and not p.stdout
        for mode in ('run','ir','asm'):
            for a,b in ((TARGETS[0],TARGETS[0]),(TARGETS[1],TARGETS[1]),
                        TARGETS,TARGETS[::-1]):
                p=launch(mode,a,b,status=2)
                assert p.stderr=='axiom: choose only one target option\n' and not p.stdout

        # Do not need an AVX2-capable CI guest to verify forwarding on the
        # run path. A local fake compiler expects the exact explicit flags
        # and writes an executable with a known result; all real code
        # inspection and native run checks above use the real compiler.
        stub=work/'argument recorder'
        stub.write_text("""#!/usr/bin/env python3
import pathlib,sys
source,level,target,output,destination=sys.argv[1:]
assert pathlib.Path(source).name=='editable fit.ax'
assert level=='-O2' and target=='-mavx2' and output=='-o'
binary=pathlib.Path(destination)
binary.write_text('#!/bin/sh\\nprintf "forwarded\\\\n"\\n')
binary.chmod(0o700)
""")
        stub.chmod(0o700)
        env['AXIOM_AXC']=str(stub)
        assert launch('run','-mavx2',path=fit).stdout=='forwarded\n'
        assert not list(work.glob('axiom.*')), 'launcher leaked temporary directory'
    print('Target launcher forwarding, inspection, native output, rejection and cleanup PASS')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('compiler',type=Path)
    p.add_argument('--root',type=Path,default=ROOT)
    args=p.parse_args()
    verify(args.compiler.resolve(),args.root.resolve())
