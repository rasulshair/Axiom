"""Prove the opt-in late LLVM cleanup policy keeps ordered native behavior."""
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'bench'))
from boundary_bench import parse_output
from saxpy_runtime_control import source as saxpy, expected as saxpy_expected
from float_edges import cases as float_cases
from ir_array_rse import cases as rse_cases
import ir_matvec_fp as matvec
import ir_stencil_fp as stencil

BASE=['--via-ir','--ir-cprop','--ir-dse','--ir-unroll=late-clean']
LEVELS=('-O2','-O3')


def verify(compiler):
    count=0
    with TemporaryDirectory(prefix='axiom-late-cleanup-') as tmp:
        work=Path(tmp)
        src=work/'case.ax';binary=work/'native'

        def build(flags):
            p=subprocess.run([compiler,src,*flags,'-o',binary],capture_output=True,timeout=60)
            assert (p.returncode,p.stdout,p.stderr)==(0,b'',b''),(flags,p.stderr)
            return subprocess.run([binary],capture_output=True,timeout=30)

        # Runtime-dependent initialization and a redundant final store:
        # the same numerical result, including all tail elements.
        for level in LEVELS:
            for n in (31,32,33):
                for repeat in (False,True):
                    s=saxpy(n,17,'runtime')
                    if repeat:s=s.replace('    let start = clock();',
                             f'    b[{n-1}] = {((n-1)%5)-2}.0;\n    let start = clock();')
                    src.write_text(s)
                    for switches in ([],['--ir-slp'],['--ir-slp','--ir-array-rse'],
                                     ['--ir-slp','--unchecked']):
                        p=build([level,*BASE,*switches])
                        assert p.returncode==0 and not p.stderr,(level,n,repeat,switches,p.stderr)
                        parse_output(p.stdout,saxpy_expected(n,17));count+=1

        # Actual reference values include integer overflow, alias/call
        # clobbering, signed zero, heap storage, and precise checked traps.
        for name,text,_,want in rse_cases():
            src.write_text(text)
            for level in LEVELS:
                p=build([level,*BASE,'--ir-slp','--ir-array-rse'])
                assert (p.returncode,p.stdout.decode(),p.stderr.decode())==want,(name,level,p.stdout,p.stderr,want)
                count+=1
        for name,text,want in float_cases():
            src.write_text(text)
            for level in LEVELS:
                p=build([level,*BASE,'--ir-slp'])
                assert (p.returncode,p.stdout.decode(),p.stderr.decode())==(0,want,''),(name,level,p.stdout,p.stderr)
                count+=1
        for case in matvec.CASES:
            want=matvec.canonical(matvec.model(*case))
            for column in (False,True):
                src.write_text(matvec.source(*case,column))
                for level in LEVELS:
                    matvec.observe(compiler,src,binary,[level,*BASE,'--ir-slp','--no-inline'],want)
                    count+=1
        for case in stencil.CASES:
            src.write_text(stencil.source(*case))
            want=stencil.canonical(stencil.model(*case))
            for level in LEVELS:
                stencil.observe(compiler,src,binary,[level,*BASE,'--ir-slp'],want)
                count+=1

        # Non-speculative cleanup may not hoist an invalid load or division
        # from a zero-trip or conditional loop, or across an observable print.
        guarded = (
            'fn run(n:i64,k:i64)->i64 {\n'
            '    let mut a:[f64;4]; a[0]=5.0;\n'
            '    for i in 0..n {\n'
            '        print(i); if i==1 { print(a[k]); }\n'
            '    } return 0;\n'
            '}\n'
        )
        division = (
            'fn run(n:i64,d:i64)->i64 {\n'
            '    for i in 0..n {\n'
            '        print(i); if i==1 { print(7/d); }\n'
            '    } return 0;\n'
            '}\n'
        )
        controls = (
            (guarded+'fn main()->i64 { return run(0,9); }', (0,'','')),
            (guarded+'fn main()->i64 { return run(1,9); }', (0,'0\n','')),
            (guarded+'fn main()->i64 { return run(3,0); }', (0,'0\n1\n5\n2\n','')),
            (guarded+'fn main()->i64 { return run(3,9); }',
             (2,'0\n1\n',f'axiom:4:{guarded.splitlines()[3].index("a[k]")+3}: index 9 outside [0, 4)\n')),
            (division+'fn main()->i64 { return run(0,0); }', (0,'','')),
            (division+'fn main()->i64 { return run(1,0); }', (0,'0\n','')),
            (division+'fn main()->i64 { return run(3,2); }', (0,'0\n1\n3\n2\n','')),
            (division+'fn main()->i64 { return run(3,0); }',
             (2,'0\n1\n',f'axiom:3:{division.splitlines()[2].index("/")+1}: invalid i64 division\n')),
        )
        for text,want in controls:
            src.write_text(text)
            for level in LEVELS:
                for switches in (['--no-inline'], ['--no-inline','--ir-slp','--ir-array-rse']):
                    p=build([level,*BASE,*switches])
                    assert (p.returncode,p.stdout.decode(),p.stderr.decode())==want,(level,switches,p.stdout,p.stderr,want)
                    count+=1

        # Invalid policy selection cannot mutate an existing destination.
        src.write_text(saxpy(33,3,'runtime'))
        # Never truncate a recently executed inode (Linux ETXTBSY). The
        # rejected compiler invocation must preserve an independent file.
        marker=work/'existing-output'
        with marker.open('xb') as stream:
            stream.write(b'keep')
        cases=(['-O2','--ir-unroll=late-clean'],['-O1',*BASE],
               ['-O0',*BASE],['-O2','--via-ir','--ir-unroll=late-clean','--check'],['-O2','--via-ir','--ir-unroll=late-clean','--dump-ir'],
               ['-O2',*BASE,'--parallel-workers=4'],['-O2',*BASE,'--ir-unroll=late'])
        for flags in cases:
            p=subprocess.run([compiler,src,*flags,'-o',marker],capture_output=True,timeout=40)
            assert p.returncode!=0 and b'--ir-unroll' in p.stderr and not p.stdout,(flags,p.stderr)
            assert marker.read_bytes()==b'keep'
        env=dict(os.environ,AXIOM_AXC=str(compiler),TMPDIR=tmp)
        for mode in ('run','ir','asm'):
            p=subprocess.run([ROOT/'axiom',mode,src,'-O2',*BASE,'--ir-slp'],cwd=work,
                             env=env,capture_output=True,timeout=40)
            assert p.returncode==0 and not p.stderr,(mode,p.stderr)
            if mode=='run':parse_output(p.stdout,saxpy_expected(33,3))
            else:assert p.stdout
        for args in (('run','-O1',*BASE),('run','-O2',*BASE,'--parallel-workers=4'),
                     ('parallel','--ir-unroll=late-clean'),('graph','--ir-unroll=late-clean')):
            p=subprocess.run([ROOT/'axiom',args[0],src,*args[1:]],cwd=work,env=env,
                             capture_output=True,timeout=40)
            assert p.returncode==2 and b'--ir-unroll' in p.stderr and not p.stdout,(args,p.stderr)
        assert not list(work.glob('axiom.*'))
    print(f'PASS late-clean policy: {count} native oracle comparisons, exact checked traps, launcher and rejection')


if __name__=='__main__':
    verify(Path(sys.argv[1]).resolve())
