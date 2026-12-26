"""Compare Axiom at several settings with an independently compiled C++ reference."""
import argparse
import math
import pathlib
import re
import subprocess
import tempfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('axc')
parser.add_argument('reference')
parser.add_argument('--graph',action='store_true')
parser.add_argument('--parallel-reference',type=pathlib.Path)
parser.add_argument('--matvec-reference',type=pathlib.Path)
parser.add_argument('--variance-reference',type=pathlib.Path)
args=parser.parse_args()
axc,ref=args.axc,args.reference
parallel_ref=args.parallel_reference or pathlib.Path(ref).with_name('parallel_example_reference')
matvec_ref=args.matvec_reference or pathlib.Path(ref).with_name('matvec_example_reference')
variance_ref=args.variance_reference or pathlib.Path(ref).with_name('variance_example_reference')
flags=[['-O0'], ['-O1'], ['-O2','--no-fold'], ['-O3','--no-dce'], ['-O3','--unchecked','-march=native']]
if args.graph:
    flags = [
        ['-O0', '--via-ir'],
        ['-O0', '--via-ir', '--ir-cprop'],
        ['-O0', '--via-ir', '--ir-dse'],
        ['-O3', '--via-ir', '--ir-cprop', '--ir-dse'],
        ['-O3', '--via-ir', '--ir-cprop', '--ir-dse', '--unchecked', '-march=native'],
    ]

def run(args):
    return subprocess.check_output(args,text=True,timeout=30).splitlines()
def compare(name,actual,expected):
    if len(actual)!=len(expected):
        raise RuntimeError((name,actual,expected))
    for a,e in zip(actual,expected):
        if a!=e and not math.isclose(float(a),float(e),rel_tol=1e-9,abs_tol=0):
            raise RuntimeError((name,a,e))
with tempfile.TemporaryDirectory() as temp:
    out=pathlib.Path(temp)/'binary'
    for folder in ['examples','bench/kernels']:
        for src in sorted((ROOT/folder).glob('*.ax')):
            example=folder=='examples'
            path=pathlib.Path(temp)/src.name
            if example:
                path=src
                special = {'parallel':parallel_ref, 'matvec':matvec_ref, 'variance':variance_ref}
                expected=run([special[src.stem]]) if src.stem in special else run([ref,'example',src.stem])
            else:
                n=41
                original=src.read_text()
                extent=re.search(r'\[f64;\s*(\d+)',original)[1]
                path.write_text(re.sub(r'\b'+extent+r'\b',str(n),original))
                expected=run([ref,src.stem,str(n)])[:1]
            for mode in flags:
                subprocess.run([axc,*mode,path,'-o',out],check=True,timeout=40)
                got=run([out])
                compare((src.name,mode),got if example else got[:1],expected)
                print('PASS',folder,src.stem,*mode)
