"""Verify storage thresholds, zeroing, borrowing and heap ownership on real binaries."""
from argparse import ArgumentParser
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from ir_constants import ROUTES
from ir_native import observe

ROOT = Path(__file__).resolve().parents[1]


def expected(stdout, allocations):
    # Each tuple is the sequence of nested live allocations before the
    # scope exits. Derive a strict LIFO event trace independently of codegen.
    lines = []
    for stack in allocations:
        lines.extend(f'alloc {n} depth={i+1}\n' for i,n in enumerate(stack))
        lines.extend(f'free {n} depth={i+1}\n' for i,n in reversed(list(enumerate(stack))))
    return (0, stdout, ''.join(lines))


def cases():
    yield 'rank-one-threshold-loop', '''fn main()->i64 {
  for step in 0..3 {
    let mut exact:[f64;8192];
    let mut above:[f64;8193];
    print(exact[8191]); print(above[8192]);
    exact[8191]=(step+1) as f64; above[8192]=exact[8191]+10.0;
    print(above[8192]);
  }
  return 0;
}
''', expected('0\n0\n11\n0\n0\n12\n0\n0\n13\n',[(8193,)]*3)
    yield 'rank-two-threshold-borrow', '''fn fill(s:mut [f64;64,128], h:mut [f64;64,129]) {
  print(s[63,127]); print(h[63,128]);
  s[63,127]=5.0; h[63,128]=s[63,127]+7.0; h[1,0]=9.0;
}
fn main()->i64 {
  let mut s:[f64;64,128]; let mut h:[f64;64,129];
  fill(s,h); print(s[63,127]); print(h[63,128]);
  print(h[0,128]); print(h[1,0]); return 0;
}
''', expected('0\n0\n5\n12\n0\n9\n',[(8256,)])
    yield 'recursive-owned-and-borrowed', '''fn descend(parent:mut [f64;8193], depth:i64)->f64 {
  let mut local:[f64;8193];
  print(local[8192]); local[8192]=depth as f64 + 10.0;
  parent[8192]=parent[8192]+1.0;
  if depth==0 {return local[8192];}
  let result=descend(local,depth-1);
  print(local[8192]); return result+local[8192];
}
fn main()->i64 {
  let mut initial:[f64;8193]; initial[8192]=20.0;
  print(descend(initial,3)); print(initial[8192]); return 0;
}
''', expected('0\n0\n0\n0\n12\n13\n14\n49\n21\n',[(8193,)*5])
    yield 'heap-forwarded-alias', '''fn update(a:[f64;8193], b:mut [f64;8193])->f64 {
  b[8192]=a[8192]+2.0; return a[8192];
}
fn forward(a:[f64;8193], b:mut [f64;8193])->f64 {
  return update(a,b);
}
fn main()->i64 {
  let mut first:[f64;8193]; let mut second:[f64;8193];
  first[8192]=4.0; second[8192]=20.0;
  print(forward(first,second)); print(second[8192]);
  print(forward(first,first)); print(first[8192]);
  print(second[8192]); return 0;
}
''', expected('4\n6\n6\n6\n6\n',[(8193,8193)])
    yield 'nested-early-return', '''fn choose(early:bool)->f64 {
  let mut outer:[f64;8193]; outer[8192]=4.0;
  if early {
    let mut middle:[f64;8194]; middle[8193]=outer[8192]+1.0;
    let mut inner:[f64;8195]; inner[8194]=middle[8193]+1.0;
    return inner[8194];
  }
  let mut later:[f64;8196]; print(later[8195]);
  later[8195]=outer[8192]+7.0; return later[8195];
}
fn main()->i64 {
  print(choose(true)); print(choose(false)); return 0;
}
''', expected('6\n0\n11\n',[(8193,8194,8195),(8193,8196)])
    yield 'zero-trip-stack-and-heap', '''fn run(n:i64)->f64 {
  let mut stack:[f64;8192];
  for i in 0..n {
    let mut heap:[f64;8193];
    print(heap[8192]); heap[8192]=(i+1) as f64;
    stack[8191]=stack[8191]+heap[8192];
  }
  return stack[8191];
}
fn main()->i64 { print(run(0)); print(run(2)); return 0; }
''', expected('0\n0\n0\n3\n',[(8193,),(8193,)])


def check(compiler,reference,work):
    routes = [(n,compiler,flags) for n,flags in ROUTES]
    if reference:
        routes.insert(0,('reference',reference,[]))
    for name,text,want in cases():
        src=work/'case.ax'
        src.write_text(text)
        for level in ('-O0','-O3'):
            for route,exe,flags in routes:
                program=work/'program'
                subprocess.run([exe,src,level,*flags,'-o',program],
                               capture_output=True,check=True,timeout=40)
                actual=observe(program)
                assert actual==(want[0],want[1],''),(name,route,level,actual,want)
                print(json.dumps(dict(case=name,route=route,level=level,kind='native',
                                      source_sha256=hashlib.sha256(text.encode()).hexdigest(),
                                      status=actual[0],stdout=actual[1],stderr=actual[2]),sort_keys=True),flush=True)
                # Audit both lowering implementations across optimization levels,
                # including the fully optimized graph. The reference is direct.
                if route not in ('reference','direct','graph','graph-both'):
                    continue
                obj=work/'case.o'
                subprocess.run([exe,src,level,*flags,'-c','-o',obj],
                               capture_output=True,check=True,timeout=40)
                subprocess.run(['cc','-std=c11','-O2','-no-pie',obj,
                                ROOT/'runtime/axiom_rt.c',ROOT/'tests/heap_boundary_audit.c',
                                '-Wl,--wrap=ax_alloc,--wrap=ax_free','-lm','-o',program],
                               capture_output=True,check=True,timeout=40)
                actual=observe(program)
                assert actual==want,(name,route,level,actual,want)
                print(json.dumps(dict(case=name,route=route,level=level,kind='allocation-audit',
                                      source_sha256=hashlib.sha256(text.encode()).hexdigest(),
                                      status=actual[0],stdout=actual[1],stderr=actual[2]),sort_keys=True),flush=True)


if __name__=='__main__':
    p=ArgumentParser(description=__doc__)
    p.add_argument('compiler',type=Path)
    p.add_argument('--reference',type=Path)
    a=p.parse_args()
    with TemporaryDirectory(prefix='axiom-heap-boundary-') as d:
        check(a.compiler.resolve(),a.reference.resolve() if a.reference else None,Path(d))
