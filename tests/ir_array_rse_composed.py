"""Check composed scalar/proof/scheduling routes against independent source oracles."""
import argparse
from datetime import datetime, timezone
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from ir_array_rse import cases
from ir_array_rse_generated import SEEDS, generator, split_graph

ROOT=Path(__file__).resolve().parents[1]
ACCEPTED='d0daefdde1502682b19a494c4e697a227745a6b8'
FLAGS=['--via-ir','--ir-cprop','--ir-dse','--ir-slp','--ir-unroll=late']
GRAPH=['--dump-ir','--ir-cprop','--ir-dse']
SOURCES=('tests/ir_array_rse.py','tests/ir_array_rse_generated.py','tests/ir_array_rse_composed.py')
ROUTES={'accepted':['-O3'],'direct':['-O3'],'without_rse':['-O3',*FLAGS],
        'with_rse':['-O3',*FLAGS,'--ir-array-rse']}


def digest(data):
    return hashlib.sha256(data.encode() if isinstance(data,str) else data).hexdigest()


def file_hash(path):
    return digest(Path(path).read_bytes())


def inputs():
    out={name:(source,removed,tuple(expected)) for name,source,removed,expected in cases()}
    for seed in SEEDS:
        source,expected,removed=generator(seed)
        out[f'generated-{seed}']=(source,removed,(0,expected,''))
    return out


def graph_proof(before,after,removed):
    if isinstance(removed,dict):
        first,last=split_graph(before),split_graph(after)
        if first.keys()!=last.keys() or set(removed)-first.keys():
            return False
        return all(first[k][0]-last[k][0]==removed.get(k,0) and first[k][1]==last[k][1] for k in first)
    return (before.count('array_store ')-after.count('array_store ')==removed and
            before.count('check_index ')==after.count('check_index '))


def run(args):
    return subprocess.run([str(x) for x in args],capture_output=True,text=True,timeout=120)


def checked(args):
    observed=run(args)
    if observed.returncode or observed.stderr:
        raise ValueError((args,observed.returncode,observed.stderr))
    return observed.stdout


def check(compiler,reference=None):
    rows=[]
    with tempfile.TemporaryDirectory(prefix='axiom composed proof ') as work:
        folder=Path(work)
        for name,(source,removed,expected) in inputs().items():
            src=folder/(name+'.ax');src.write_text(source)
            before=checked([compiler,src,*GRAPH]);after=checked([compiler,src,*GRAPH,'--ir-array-rse'])
            assert graph_proof(before,after,removed),(name,'composed store/check inventory')
            row=dict(name=name,source_sha256=digest(source),removed=removed,
                     before=before,after=after,before_sha256=digest(before),after_sha256=digest(after),observations=[])
            for route,flags in ROUTES.items():
                if route=='accepted' and reference is None:continue
                chosen=reference if route=='accepted' else compiler
                exe=folder/'native'
                assert not checked([chosen,src,*flags,'-o',exe]),(name,route,'unexpected compiler stdout')
                actual=run([exe]); got=(actual.returncode,actual.stdout,actual.stderr)
                assert got==expected,(name,route,got,expected)
                obs=dict(route=route,flags=flags,result=got,binary_sha256=file_hash(exe));exe.unlink()
                if route in ('without_rse','with_rse'):
                    raw=checked([compiler,src,*flags,'--emit-llvm'])
                    assert raw and '@ax_team_run(' not in raw,(name,route,'unexpected dispatch')
                    obs.update(raw_ir=raw,ir_sha256=digest(raw))
                row['observations'].append(obs)
            rows.append(row)
            print('PASS',name,'composed proof, preserved checks and exact native outputs',flush=True)
    return rows


def record(compiler,reference,output,provenance):
    p=json.loads(provenance.read_text());base=p['candidate_revision']
    # Use the verified pinned published compiler source and separately installed
    # reference. Neither a later driver edit nor a worktree name is evidence.
    assert p['reference_revision']==ACCEPTED
    assert checked(['git','-C',ROOT,'rev-parse',base+'^{tree}']).strip()==p['candidate_tree']
    assert checked(['git','-C',ROOT,'rev-parse',ACCEPTED+'^{tree}']).strip()==p['reference_tree']
    assert checked(['git','-C',ROOT,'diff','--exit-code',base,'HEAD','--','src','include','runtime'])==''
    assert file_hash(compiler)==p['candidate_sha256'] and file_hash(reference)==p['reference_sha256']
    assert file_hash(compiler.parent/'libaxiom_rt.a')==p['candidate_runtime_sha256']
    assert file_hash(reference.parent/'libaxiom_rt.a')==p['reference_runtime_sha256']
    data=dict(schema=1,utc=datetime.now(timezone.utc).isoformat(),provenance=p,
              provenance_sha256=file_hash(provenance),compiler_version=checked([compiler,'--version']).strip(),
              reference_version=checked([reference,'--version']).strip(),
              sources={name:file_hash(ROOT/name) for name in SOURCES},rows=check(compiler,reference))
    with output.open('xb') as f:
        f.write(gzip.compress((json.dumps(data,separators=(',',':'))+'\n').encode(),mtime=0))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler',type=Path)
    parser.add_argument('--reference',type=Path)
    parser.add_argument('--record',type=Path)
    parser.add_argument('--provenance',type=Path)
    args=parser.parse_args()
    if args.record:
        if not args.reference or not args.provenance or args.record.exists():
            parser.error('--record requires a separately installed reference, provenance and unused output path')
        record(args.compiler.resolve(),args.reference.resolve(),args.record.resolve(),args.provenance.resolve())
    else:
        if args.provenance:parser.error('--provenance requires --record')
        check(args.compiler.resolve(),args.reference.resolve() if args.reference else None)
