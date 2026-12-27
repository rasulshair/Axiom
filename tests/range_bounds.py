"""Independent exact-output checks for evaluation and snapshots of counted ranges."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from ir_constants import ROUTES


def cases():
    # Both bound calls mutate the same array; the upper bound must observe
    # the lower call, then be snapshotted before the body overwrites it.
    yield 'effectful-bounds', '''fn low(a:mut [f64;1])->i64 {
    print(a[0]); a[0]=2.0; return 1;
}
fn high(a:mut [f64;1])->i64 {
    print(a[0]); a[0]=3.0; return 4;
}
fn main()->i64 {
    let mut a:[f64;1]; a[0]=1.0;
    for i in low(a)..high(a) {print(i); print(a[0]); a[0]=9.0;}
    print(a[0]); return 0;
}
''', (0,'1\n2\n1\n3\n2\n9\n3\n9\n9\n','')

    # Empty and reversed ranges still evaluate both endpoints exactly once;
    # a skipped body must not evaluate its invalid division.
    yield 'zero-trip-effects', '''fn note(x:i64)->i64 {print(x);return x;}
fn main()->i64 {
    for i in note(3)..note(3) {print(1/0);}
    for i in note(4)..note(2) {print(1/0);}
    print(99); return 0;
}
''', (0,'3\n3\n4\n2\n99\n','')

    # Body mutates both endpoint bindings; each nested range binds a fresh
    # index and evaluates both expressions against the outer index.
    yield 'shadowed-snapshots', '''fn note(x:i64)->i64 {print(x);return x;}
fn main()->i64 {
    let mut lower=1; let mut upper=3;
    for i in note(lower)..note(upper) {
        lower=9; upper=0; print(i);
        for i in note(i)..note(i+2) {print(i+10);}
        print(i+100);
    }
    print(lower);print(upper);return 0;
}
''', (0,'1\n3\n1\n1\n3\n11\n12\n101\n2\n2\n4\n12\n13\n102\n9\n0\n','')

    # Endpoints are dynamic calls and half-open ranges at both signed
    # boundaries must terminate without incrementing INT64_MAX.
    high,low=(1<<63)-1,-(1<<63)
    source='''fn note(x:i64)->i64 {print(x);return x;}
fn main()->i64 {
    for i in note(-9223372036854775808)..note(-9223372036854775806) { print(i); }
    for i in note(9223372036854775805)..note(9223372036854775807) { print(i); }
    for i in note(9223372036854775807)..note(-9223372036854775808) {print(1/0);}
    return 0;
}
'''
    values=[]
    for first,last in ((low,low+2),(high-2,high),(high,low)):
        values.extend([first,last])
        values.extend(range(first,last))
    yield 'signed-extreme-endpoints',source,(0,''.join(f'{v}\n' for v in values),'')

    for name,line,stdout in (
        ('lower-traps','    for i in note(10)/0..note(20) { print(i); }','10\n'),
        ('upper-traps','    for i in note(10)..note(20)/0 { print(i); }','10\n20\n'),
    ):
        source='fn note(x:i64)->i64 {print(x);return x;}\nfn main()->i64 {\n'+line+'\n    print(99);return 0;\n}\n'
        yield name,source,(2,stdout,f'axiom:3:{line.index("/")+1}: invalid i64 division\n')


def check(compiler, reference=None):
    modes = [(name,compiler,flags) for name,flags in ROUTES]
    modes.append(('direct-unfolded',compiler,['--no-fold','--no-dce']))
    if reference:
        modes.insert(0,('reference',reference,[]))
    with tempfile.TemporaryDirectory(prefix='axiom range bounds ') as temp:
        work=Path(temp)
        for name,source,expected in cases():
            path=work/(name+'.ax')
            path.write_text(source)
            for level in ('-O0','-O3'):
                for route,exe,flags in modes:
                    binary=work/f'{name}-{level}-{route}'
                    compile=subprocess.run([exe,path,level,*flags,'-o',binary],
                                           capture_output=True,text=True,timeout=30,check=True)
                    assert not compile.stdout and not compile.stderr,(name,level,route,compile.stderr)
                    run=subprocess.run([binary],capture_output=True,text=True,timeout=10)
                    observed=(run.returncode,run.stdout,run.stderr)
                    assert observed==expected,(name,level,route,expected,observed)
                    print(json.dumps(dict(kind='range-bounds',case=name,source_sha256=hashlib.sha256(source.encode()).hexdigest(),
                                          level=level,route=route,status=run.returncode,stdout=run.stdout,stderr=run.stderr)))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler',type=Path)
    parser.add_argument('--reference',type=Path)
    args=parser.parse_args()
    check(args.compiler.resolve(),args.reference.resolve() if args.reference else None)
