"""Dependent successive callbacks, serial alias refusal and precise post-dispatch traps."""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from parallel_float_composed import ROUTES, mode_names, file_hash
ROOT = Path(__file__).resolve().parents[1]
CASES = (('chain', 1), ('chain', 17), ('chain', 33), ('chain', 8193),
         ('shift', 7), ('shift', 33), ('shift', 257), ('trap', 9), ('trap', 33))
MARKER = 'multi-dispatch native comparisons; exact dependent outputs and checked traps matched'


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def program(kind, n):
    array = f'[f64; {n}]'
    first = f'fn first(x: {array}, y: mut {array}) {{\n  for i in 0..{n} {{ y[i] = x[i] + 2.0; }}\n}}\n'
    second = f'fn second(x: {array}, y: mut {array}) {{\n  for i in 0..{n} {{ y[i] = x[i] * 3.0; }}\n}}\n'
    refused = shift = end = ''
    if kind == 'shift':
        refused = f'fn shifted(x: {array}, y: mut {array}) {{\n  for i in 1..{n} {{ y[i] = x[i-1] + 1.0; }}\n}}\n'
        shift = '  shifted(c,c);\n'
    elif kind == 'trap':
        refused = f'fn bad(x: {array}, y: mut {array}) {{\n  for i in 0..{n+1} {{ y[i] = x[i]; }}\n}}\n'
        end = '  print(99);\n  bad(d,c);\n'
    elif kind != 'chain':
        raise ValueError('unknown multi-dispatch case')
    source = first+second+refused+f'''fn main()->i64 {{
  let mut a: {array}; let mut b: {array}; let mut c: {array}; let mut d: {array};
  for i in 0..{n} {{ a[i] = (i%11-5) as f64; }}
  first(a,b);
  second(b,c);
{shift}  first(c,d);
  for i in 0..{n} {{ print(b[i]); print(c[i]); print(d[i]); }}
{end}  return 0;
}}
'''
    # Integer-valued independent oracle: all selected values are exactly
    # representable in binary64. The shifted alias intentionally reads the
    # preceding updated element, not the original input snapshot.
    b = [i%11-5+2 for i in range(n)]
    c = [x*3 for x in b]
    if kind == 'shift':
        for i in range(1, n):
            c[i] = c[i-1]+1
    d = [x+2 for x in c]
    expected = ''.join(f'{x}\n{y}\n{z}\n' for x,y,z in zip(b,c,d))
    diagnostic = ''
    if kind == 'trap':
        expected += '99\n'
        line, column = next((i+1, text.index('y[i]')+3)
                            for i,text in enumerate(source.splitlines()) if 'y[i] = x[i];' in text)
        diagnostic = f'axiom:{line}:{column}: index {n} outside [0, {n})\n'
    return source, expected, diagnostic


def inspect_ir(ir, parallel, trap):
    names = sorted(re.findall(r'^define [^\n]*@ax\.parallel\.([^.(]+)\.', ir, re.M))
    calls = {name: [line.strip() for line in ir.splitlines()
                    if 'call ' in line and f'@ax_team_{name}(' in line]
             for name in ('create','run','destroy')}
    if parallel:
        targets = [re.search(r'@ax\.parallel\.([^.(]+)\.', line) for line in calls['run']]
        if names != ['first','second'] or any(target is None for target in targets):
            raise ValueError('multi-dispatch callback legality')
        if sorted(target[1] for target in targets) != ['first','first','second']:
            raise ValueError('multi-dispatch static call targets')
        # LLVM block layout is not execution order. Dynamic order is
        # checked independently by the instrumented native wrapper.
        # The guaranteed trapping program terminates rather than returning.
        if len(calls['create']) != 1 or len(calls['destroy']) != (0 if trap else 1):
            raise ValueError('multi-dispatch static team lifetime')
    elif names or any(calls.values()):
        raise ValueError('multi-dispatch serial route contains worker operations')
    return dict(callbacks=names, create=len(calls['create']), run=len(calls['run']),
                destroy=len(calls['destroy']))


def pass_line(kind, n, source, answer, diagnostic):
    return (f'PASS multi-dispatch {kind}-{n}: {digest(source)} {digest(answer)} '
            f'{digest(diagnostic)} exit={2 if diagnostic else 0}')


def run(compiler, reference=None):
    records = []
    with tempfile.TemporaryDirectory(prefix='axiom multi-dispatch ') as folder:
        work = Path(folder)
        for kind,n in CASES:
            source, expected, diagnostic = program(kind,n)
            name = f'{kind}-{n}'
            src = work/(name+'.ax')
            src.write_text(source)
            for mode in mode_names(reference is not None):
                binary = reference if mode == 'reference-direct' else compiler
                exe = work/(name+'-'+mode)
                cmd = [binary, src, '-O3', *ROUTES[mode]]
                build = subprocess.run([*cmd,'-o',exe], capture_output=True, text=True, timeout=90)
                if (build.returncode,build.stdout,build.stderr) != (0,'',''):
                    raise RuntimeError(f'{name}/{mode}: build failed: {build.stderr}')
                actual = subprocess.run([exe], capture_output=True, text=True, timeout=30)
                if (actual.returncode,actual.stdout,actual.stderr) != (2 if diagnostic else 0,expected,diagnostic):
                    raise RuntimeError(f'{name}/{mode}: exact native oracle mismatch: {actual!r}')
                ir = subprocess.run([*cmd,'--emit-llvm'], capture_output=True, text=True, timeout=90)
                if ir.returncode or ir.stderr or 'define ' not in ir.stdout:
                    raise RuntimeError(f'{name}/{mode}: LLVM emission failed: {ir.stderr}')
                lifecycle = inspect_ir(ir.stdout, mode=='parallel-all', bool(diagnostic))
                records.append(dict(kind=kind,n=n,case=name,mode=mode,flags=ROUTES[mode],opt='-O3',
                                    source_sha256=digest(source),status=actual.returncode,
                                    stdout=actual.stdout,stdout_sha256=digest(actual.stdout),
                                    stderr=actual.stderr,stderr_sha256=digest(actual.stderr),
                                    llvm_ir=ir.stdout,ir_sha256=digest(ir.stdout),
                                    executable_sha256=file_hash(exe),lifecycle=lifecycle))
            print(pass_line(kind,n,source,expected,diagnostic),flush=True)
    print(f'PASS {len(records)} {MARKER}',flush=True)
    return records


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler',type=Path)
    parser.add_argument('--reference',type=Path)
    parser.add_argument('--record',type=Path)
    parser.add_argument('--compiler-revision')
    parser.add_argument('--reference-revision')
    args=parser.parse_args()
    if args.record and not (args.reference and args.compiler_revision and args.reference_revision):
        parser.error('recording requires separate reference and verified revisions')
    if args.record and args.record.exists():
        parser.error('record already exists')
    compiler=args.compiler.resolve()
    reference=args.reference.resolve() if args.reference else None
    if compiler==reference:
        parser.error('reference and compiler must be independently installed')
    rows=run(compiler,reference)
    if args.record:
        record=dict(schema=1,utc=datetime.now(timezone.utc).isoformat(),generator_sha256=file_hash(__file__),
                    compiler_revision=args.compiler_revision,reference_revision=args.reference_revision,
                    compiler_sha256=file_hash(compiler),reference_sha256=file_hash(reference),
                    runtime_sha256=file_hash(compiler.parent/'libaxiom_parallel_rt.a'),records=rows)
        sys.path.insert(0,str(ROOT/'scripts'))
        from parallel_multi_dispatch_evidence import validate
        validate(record)
        with args.record.open('xb') as stream:
            stream.write(gzip.compress((json.dumps(record,indent=2)+'\n').encode(),mtime=0))


if __name__=='__main__':
    main()
