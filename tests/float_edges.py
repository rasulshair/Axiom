"""Exact boundary semantics across optimization levels and the experimental graph."""
from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from ir_constants import ROUTES

# Boolean output avoids differences in decimal formatting of subnormals,
# infinity and NaN. All values are derivable from binary64 rounding rules.
def cases():
    yield 'decimal-rounding', '''fn main()->i64 {
    print(5e-324 > 0.0);
    print(5e-324 / 2.0 == 0.0);
    print(2.2250738585072014e-308 / 2.0 > 0.0);
    print(2.2250738585072011e-308 < 2.2250738585072014e-308);
    print(1.00000000000000011102230246251565404236316680908203125 == 1.0);
    print(1.00000000000000011102230246251565404236316680908203126 > 1.0);
    let largest=1.7976931348623157e308;
    print(largest+largest > largest);
    return 0;
}
''', 'true\n'*7
    yield 'conversion-ties', '''fn main()->i64 {
    print((9007199254740993 as f64)==9007199254740992.0);
    print((9007199254740995 as f64)==9007199254740996.0);
    print((-9007199254740993 as f64)==-9007199254740992.0);
    print((9223372036854775807 as f64)==9223372036854775808.0);
    print((-9223372036854775808 as f64)==-9223372036854775808.0);
    return 0;
}
''', 'true\n'*5
    yield 'signed-zero-join', '''fn choose(b:bool)->f64 {
    let mut z=0.0;
    if b {z=-0.0;} else {z=0.0;}
    return z;
}
fn main()->i64 {
    print(1.0/choose(true)<0.0);
    print(1.0/choose(false)>0.0);
    let mut x=-0.0;
    for i in 0..3 {
        print(1.0/x<0.0);
        x=-x;
    }
    print(1.0/(0.0 * -1.0)<0.0);
    print(1.0/abs(-0.0)>0.0);
    return 0;
}
''', 'true\ntrue\ntrue\nfalse\ntrue\ntrue\ntrue\n'
    yield 'unordered-and-infinity', '''fn main()->i64 {
    let n=sqrt(-1.0);
    let inf=1.0/0.0;
    print(n==n);
    print(n!=n);
    print(n<0.0);
    print(n<=0.0);
    print(n>0.0);
    print(n>=0.0);
    print(0.0<n);
    print(0.0>=n);
    let q=0.0*n;
    print(q!=q);
    let r=inf-inf;
    print(r!=r);
    print(min(n,2.0)==2.0);
    print(max(2.0,n)==2.0);
    let m=min(n,n);
    print(m!=m);
    return 0;
}
''', 'false\ntrue\n'+'false\n'*6+'true\n'*5


def check(compiler, reference=None):
    modes = [(name, compiler, flags) for name, flags in ROUTES]
    modes.append(('direct-unfolded', compiler, ['--no-fold', '--no-dce']))
    if reference:
        modes.insert(0, ('reference', reference, []))
    with TemporaryDirectory(prefix='axiom-float-edges-') as directory:
        work = Path(directory)
        for name, source, expected in cases():
            path = work/(name+'.ax')
            path.write_text(source)
            for level in ('-O0', '-O1', '-O2', '-O3'):
                for route, exe, flags in modes:
                    target = work/(name+level+route)
                    compiled = subprocess.run([exe, path, level, *flags, '-o', target],
                                              capture_output=True, check=True, timeout=30)
                    assert not compiled.stdout and not compiled.stderr, (name, level, route,
                                                                        compiled.stdout, compiled.stderr)
                    run = subprocess.run([target], capture_output=True, text=True, timeout=10)
                    assert (run.returncode, run.stdout, run.stderr) == (0, expected, ''), (
                        name, level, route, expected, run.returncode, run.stdout, run.stderr)
                    print(json.dumps(dict(case=name, source_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                                          level=level, route=route, status=run.returncode,
                                          stdout=run.stdout, stderr=run.stderr)))


if __name__ == '__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('compiler',type=Path)
    p.add_argument('--reference',type=Path)
    a=p.parse_args()
    check(a.compiler.resolve(),a.reference.resolve() if a.reference else None)
