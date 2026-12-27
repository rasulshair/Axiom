"""Run editable large-offset variance inputs against an exact rational oracle."""
import argparse
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from ir_constants import ROUTES
from ir_native import observe

ROOT=Path(__file__).resolve().parents[1]

def cases():
    source=(ROOT/'examples/variance.ax').read_text()
    # Each edited program is a different numerical situation; only the
    # expected fractional result is calculated in Python, not Welford.
    for name,values in (
        ('large-offset',(1000000000001,1000000000003,1000000000005,1000000000007)),
        ('edited-outlier',(1000000000001,1000000000003,1000000000005,1000000000011)),
        ('constant',(1000000000001,)*4),
        ('negative-offset',(-1000000000007,-1000000000005,-1000000000003,-1000000000001)),
        ('permuted-offset',(1000000000007,1000000000005,1000000000003,1000000000001)),
    ):
        lines=source.splitlines(keepends=True)
        for i,reading in enumerate(values):
            anchor=f'    values[{i}] = '
            line=next(j for j,s in enumerate(lines) if s.startswith(anchor))
            lines[line]=f'{anchor}{reading}.0;\n'
        text=''.join(lines)
        mean=Fraction(sum(values),len(values))
        variance=sum((Fraction(v)-mean)**2 for v in values)/len(values)
        assert mean.denominator==variance.denominator==1
        yield name,text,(0,f'{mean.numerator}\n{variance.numerator}\n','')


def run(compiler,reference,work):
    routes=[(n,compiler,flags) for n,flags in ROUTES]
    if reference:
        routes.insert(0,('reference',reference,[]))
    for name,text,want in cases():
        src=work/'case.ax'
        src.write_text(text)
        binary=work/'program'
        for level in ('-O0','-O3'):
            for route,exe,flags in routes:
                subprocess.run([exe,src,level,*flags,'-o',binary],capture_output=True,
                               check=True,timeout=40)
                actual=observe(binary)
                assert actual==want,(name,route,level,actual,want)
                print(json.dumps(dict(case=name,route=route,level=level,
                                      source_sha256=hashlib.sha256(text.encode()).hexdigest(),
                                      status=actual[0],stdout=actual[1],stderr=actual[2]),sort_keys=True),
                      flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('compiler',type=Path)
    p.add_argument('--reference',type=Path)
    a=p.parse_args()
    with TemporaryDirectory(prefix='axiom-variance-') as d:
        run(a.compiler.resolve(),a.reference.resolve() if a.reference else None,Path(d))
