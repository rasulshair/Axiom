"""Compare generated numerical legality and exact checked traps across all explicit IR passes."""
import argparse
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from parallel_generated import cases, case, oracle_error, digest
from parallel_float_composed import ROUTES, dispatch, file_hash, mode_names

ROOT = Path(__file__).resolve().parents[1]
MARKER = 'generated all-pass native comparisons; exact checked traps and callback legality matched'

def pass_line(name, source, expected, diagnostic, eligible, trap):
    return (f'PASS generated-composed {name}: {digest(source)} {digest(expected)} '
            f'{digest(diagnostic)} exit={2 if trap else 0} eligible={eligible}')


def run(compiler, reference=None):
    modes = mode_names(reference is not None)
    rows = []
    with tempfile.TemporaryDirectory(prefix='axiom generated composition ') as folder:
        root = Path(folder)
        for ordinal, (kind,n) in enumerate(cases()):
            source, expected, eligible, trap = case(kind,n,ordinal)
            diagnostic = oracle_error(source,n,trap)
            name = f'{kind}-{n}'
            src = root/(name+'.ax')
            src.write_text(source)
            for mode in modes:
                binary = reference if mode == 'reference-direct' else compiler
                target = root/(name+'-'+mode)
                cmd = [binary,src,'-O3',*ROUTES[mode]]
                b = subprocess.run([*cmd,'-o',target],capture_output=True,text=True,timeout=90)
                if (b.returncode,b.stdout,b.stderr) != (0,'',''):
                    raise RuntimeError(f'{name}/{mode}: build failed: {b.stderr}')
                r = subprocess.run([target],capture_output=True,text=True,timeout=30)
                if (r.returncode,r.stdout,r.stderr) != (2 if trap else 0, expected, diagnostic):
                    raise RuntimeError(f'{name}/{mode}: native oracle mismatch: {r!r}')
                ir = subprocess.run([*cmd,'--emit-llvm'],capture_output=True,text=True,timeout=90)
                wanted = eligible and mode == 'parallel-all'
                if ir.returncode or ir.stderr or 'define ' not in ir.stdout or dispatch(ir.stdout) != wanted:
                    raise RuntimeError(f'{name}/{mode}: callback legality/IR mismatch: {ir.stderr}')
                rows.append(dict(case=name,kind=kind,n=n,ordinal=ordinal,source_sha256=digest(source),
                                 mode=mode,flags=ROUTES[mode],opt='-O3',status=r.returncode,
                                 stdout=r.stdout,stdout_sha256=digest(r.stdout),
                                 stderr=r.stderr,stderr_sha256=digest(r.stderr),
                                 llvm_ir=ir.stdout,dispatch=wanted,
                                 executable_sha256=file_hash(target),ir_sha256=digest(ir.stdout)))
            print(pass_line(name, source, expected, diagnostic, eligible, trap), flush=True)
    print(f'PASS {len(rows)} {MARKER}',flush=True)
    return rows

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('compiler',type=Path)
    p.add_argument('--reference',type=Path)
    p.add_argument('--record',type=Path)
    p.add_argument('--compiler-revision')
    p.add_argument('--reference-revision')
    a=p.parse_args()
    if a.record and not (a.reference and a.compiler_revision and a.reference_revision):
        p.error('recording requires separate reference and verified revisions')
    if a.record and a.record.exists():
        p.error('record already exists')
    compiler=a.compiler.resolve()
    reference=a.reference.resolve() if a.reference else None
    if reference == compiler:
        p.error('reference and candidate must be independently installed')
    rows=run(compiler, reference)
    if a.record:
        record=dict(schema=1,utc=datetime.now(timezone.utc).isoformat(),
                    generator_sha256=file_hash(ROOT/'tests/parallel_generated.py'),
                    verifier_sha256=file_hash(__file__),
                    compiler_sha256=file_hash(compiler),reference_sha256=file_hash(reference),
                    runtime_sha256=file_hash(compiler.parent/'libaxiom_parallel_rt.a'),
                    compiler_revision=a.compiler_revision, reference_revision=a.reference_revision,
                    records=rows)
        sys.path.insert(0,str(ROOT/'scripts'))
        from parallel_generated_composed_evidence import validate
        validate(record)
        with a.record.open('xb') as out:
            out.write(gzip.compress((json.dumps(record,indent=2)+'\n').encode(),mtime=0))

if __name__ == '__main__':
    main()
