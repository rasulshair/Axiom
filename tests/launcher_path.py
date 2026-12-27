"""Verify an explicit AXIOM_AXC path is relative to the caller, not searched on PATH."""
from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path
import os
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def check(compiler):
    expected = (ROOT/'examples/variance.out').read_text()
    results = []
    with tempfile.TemporaryDirectory(prefix='axiom explicit compiler ') as tmp:
        work = Path(tmp)
        (work/'axc').symlink_to(compiler)
        nested = work/'compiler directory'
        nested.mkdir()
        (nested/'axc').symlink_to(compiler)
        source = work/'copied variance.ax'
        source.write_bytes((ROOT/'examples/variance.ax').read_bytes())
        for explicit in ('axc','./axc','compiler directory/axc',str(compiler)):
            for mode,flags in (('check',[]),('run',['-O3']),('run',['-O3','--via-ir','--ir-cprop','--ir-dse'])):
                p = subprocess.run([ROOT/'axiom',mode,source.name,*flags],cwd=work,
                                   env=dict(os.environ,AXIOM_AXC=explicit),capture_output=True,text=True,timeout=40)
                # Normalize only the temporary directory and explicit absolute compiler path.
                error = p.stderr.replace(str(ROOT/'axiom'),'./axiom').replace(str(work),'<scratch>')
                good = p.returncode==0 and p.stdout==('' if mode=='check' else expected) and not p.stderr
                results.append(dict(path='absolute' if explicit==str(compiler) else explicit,
                                    mode=mode,flags=flags,status=p.returncode,stdout=p.stdout,stderr=error,passed=good))
    return dict(launcher_sha256=hashlib.sha256((ROOT/'axiom').read_bytes()).hexdigest(),
                compiler_sha256=hashlib.sha256(compiler.read_bytes()).hexdigest(),
                source_sha256=hashlib.sha256((ROOT/'examples/variance.ax').read_bytes()).hexdigest(),
                tests_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),observations=results)


if __name__=='__main__':
    parser=ArgumentParser(description=__doc__)
    parser.add_argument('compiler',type=Path)
    parser.add_argument('--output',type=Path)
    args=parser.parse_args()
    record=check(args.compiler.resolve())
    if args.output:
        if args.output.exists():
            raise FileExistsError(args.output)
        args.output.write_text(json.dumps(record,indent=2)+'\n')
    for row in record['observations']:
        print(row['path'],row['mode'],*row['flags'],'PASS' if row['passed'] else 'FAIL')
    if not all(row['passed'] for row in record['observations']):
        raise SystemExit('FAIL explicit compiler path resolution')
    print('PASS explicit compiler paths resolve relative to caller')
