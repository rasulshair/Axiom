"""Load and validate the exact post-unroll experiment; no new timing at replay."""
import gzip
import json
from pathlib import Path
import re
from statistics import median

from boundary_bench import digest, parse_output
from saxpy_checked_archive import encoded, key, stem
from saxpy_checked_composition import CASES, REPEATS, ROUNDS, cpp_program, program, trap_expected, trap_program
from saxpy_late_cleanup import BASELINE, FAMILIES, MODES, PREVIOUS, SAFETIES, SOURCES, flags, order
from saxpy_padding_study import static_counts
from saxpy_runtime_control import expected
from saxpy_store_evidence import sha

FOCUS = (32, False, 2)
HASHES = ('binary_sha256', 'llvm_sha256', 'asm_sha256')
CHECKED = [f'{f}:checked' for f in FAMILIES]


def need(condition, detail):
    if not condition:
        raise ValueError('post-unroll cleanup: '+detail)


def publish(raw, path):
    """Partition by matched case; reconstruct original canonical JSON exactly."""
    data = json.loads(gzip.decompress(raw.read_bytes()))
    folder = path.with_suffix('')
    if path.exists():
        raise FileExistsError(path)
    folder.mkdir()
    manifest={k:v for k,v in data.items() if k not in ('cases','observations')}
    manifest.update(raw_json_sha256=digest(encoded(data)), chunks=[])
    for c in data['cases']:
        k=key(c)
        body=encoded(dict(case=c,observations=[r for r in data['observations'] if key(r)==k]))
        name=stem(k)+'.json'
        with (folder/name).open('xb') as out:out.write(body)
        manifest['chunks'].append(dict(n=k[0],repeated=k[1],level=k[2],name=name,sha256=digest(body)))
    with path.open('xb') as out:out.write(encoded(manifest))
    need(encoded(load(path))==encoded(data),'partition reconstruction')


def load(path):
    manifest=json.loads(path.read_bytes())
    need([key(c) for c in manifest['chunks']]==list(CASES),'chunk inventory')
    result={k:v for k,v in manifest.items() if k not in ('raw_json_sha256','chunks')}
    result.update(cases=[],observations=[])
    for chunk in manifest['chunks']:
        k=key(chunk)
        name=stem(k)+'.json'
        need(chunk['name']==name,'unexpected chunk path')
        raw=(path.with_suffix('')/name).read_bytes()
        need(digest(raw)==chunk['sha256'],'chunk digest')
        x=json.loads(raw)
        need(key(x['case'])==k and all(key(r)==k for r in x['observations']),'mismatched chunk')
        result['cases'].append(x['case'])
        result['observations']+=x['observations']
    result['observations'].sort(key=lambda r:(r['round'],r['position']))
    need(digest(encoded(result))==manifest['raw_json_sha256'],'reconstructed raw digest')
    return result


def validate(data, root=Path('.')):
    need(data.get('schema')==1 and data.get('baseline')==BASELINE
         and sha(data.get('candidate_base'),40) and data.get('repeats')==REPEATS
         and data.get('rounds')==ROUNDS and data.get('warmups')==1,'protocol')
    for k in ('compiler_sha256','baseline_sha256','compiler_runtime_sha256','baseline_runtime_sha256'):
        need(sha(data.get(k)),'compiler/runtime digest')
    # Compiler files are historical fingerprints, not constraints on future
    # development. Check the immutable measurement scripts on each replay.
    need(set(data['sources'])==set(SOURCES) and all(sha(x) for x in data['sources'].values()),'source inventory')
    for p in SOURCES:
        if p.startswith('bench/'):
            need(data['sources'][p]==digest((root/p).read_bytes()),'runner source hash')
    host=data['host']
    need(type(host.get('core')) is int and host['core'] in host.get('allowed_cpus',[])
         and str(host.get('llvm','')).startswith('18.') and bool(host.get('cpu')) and bool(host.get('clang')),'host')
    need([key(c) for c in data['cases']]==list(CASES),'case inventory')
    hashes={}
    for c in data['cases']:
        n,repeated,level=key(c)
        need(type(repeated) is bool and c['source_sha256']==digest(program(n,repeated).encode())
             and c['cpp_source_sha256']==digest(cpp_program(root,n,repeated).encode())
             and c['trap_source_sha256']==digest(trap_program(n,repeated).encode()),'source hashes')
        need([m['mode'] for m in c['modes']]==list(MODES),'mode inventory')
        for row in c['modes']:
            m=row['mode']
            need(row['flags']==flags(n,level,m) and all(sha(row[h]) for h in HASHES),'mode flags/hash')
            hashes[n,repeated,level,m]=row
            focus=key(c)==FOCUS and m.endswith(':checked')
            if focus:
                need(digest(row['llvm'].encode())==row['llvm_sha256']
                     and digest(row['asm'].encode())==row['asm_sha256'],'focus artifacts')
                need(static_counts(row['llvm'],row['asm'])==row['counts'],'focus counts')
            else:
                need('llvm' not in row and 'asm' not in row,'unexpected focal artifacts')
        need([t['mode'] for t in c['traps']]==CHECKED,'checked trap inventory')
        for t in c['traps']:
            need(sha(t['binary_sha256']) and type(t['returncode']) is int
                 and {k:t[k] for k in ('returncode','stdout','stderr')}==trap_expected(n),'checked trap outcome')
        need([r['mode'] for r in c['unchanged']]==[f'{f}:{s}' for s in SAFETIES for f in PREVIOUS],
             'prior schedule inventory')
        for r in c['unchanged']:
            need(set(r['candidate'])==set(r['baseline'])==set(HASHES)
                 and all(sha(v) for v in r['candidate'].values()) and r['baseline']==r['candidate'],
                 'prior schedule changed')
            mode=r['mode']
            if mode in MODES:
                need(r['candidate']=={h:hashes[n,repeated,level,mode][h] for h in HASHES},
                     'prior schedule not matched to timed artifact')
    planned=[(r,i,*k) for r in range(-1,ROUNDS) for i,k in enumerate(order(r))]
    rows=data['observations']
    need([(r['round'],r['position'],*key(r),r['mode']) for r in rows]==planned,'sample inventory/order')
    samples={(*key,m):[] for key in CASES for m in MODES}
    for row in rows:
        n,repeated,level=key(row);mode=row['mode']
        need(type(repeated) is bool and type(row['returncode']) is int and row['returncode']==0
             and row['stderr']=='' and type(row['wall_ns']) is int and row['wall_ns']>0,'native process')
        try:
            time=parse_output(row['stdout'].encode('ascii'),expected(n,REPEATS))
        except (KeyError,AttributeError,UnicodeError,ValueError) as exc:
            raise ValueError('post-unroll cleanup: full output') from exc
        need(time==row['kernel_seconds'],'kernel time mismatch')
        if row['round']>=0:samples[n,repeated,level,mode].append(float(time))
    result={}
    for case in CASES:
        for safety in SAFETIES:
            names=('cpp',*(f'{f}:{safety}' for f in FAMILIES))
            t={m:samples[*case,m] for m in names}
            paired={}
            for old,new in (('late','clean'),('rse','rse-clean')):
                a,b=f'{old}:{safety}',f'{new}:{safety}'
                ratios=[y/x for x,y in zip(t[a],t[b])]
                paired[old]=(median(ratios),min(ratios),max(ratios),
                             hashes[*case,a]['binary_sha256']==hashes[*case,b]['binary_sha256'])
            result[*case,safety]=dict(medians={m:median(v) for m,v in t.items()},paired=paired)
    return result


def focus_loop(data):
    case=next(c for c in data['cases'] if key(c)==FOCUS)
    result={}
    for m in case['modes']:
        if not m['mode'].endswith(':checked'):
            continue
        asm=m['asm']
        labels=list(re.finditer(r'(?m)^([.]LBB[0-9_]+):$',asm))
        backedges=[]
        for label in labels:
            for back in re.finditer(r'(?m)^\s*jne\s+'+re.escape(label.group(1))+r'\s*$',asm):
                if label.end()<back.start():
                    loop=asm[label.end():back.start()]
                    if len(re.findall(r'(?m)^\s*addq\s+\$-16,',loop))==1:
                        backedges.append(loop)
        need(len(backedges)==1,'focus loop repeat backedge')
        loop=backedges[0]
        result[m['mode']]=dict(packed_multiply=len(re.findall(r'\bvmulpd\b',loop)),
            packed_add=len(re.findall(r'\bvaddpd\b',loop)),
            stack_operand_instructions=sum('(%rsp)' in line for line in loop.splitlines()),
            packed_stack_stores=len(re.findall(r'(?m)^\s*vmovupd\s+%zmm[0-9]+,\s*(?:-?[0-9]+)?\(%rsp\)',loop)))
    return result


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('raw',type=Path)
    p.add_argument('manifest',type=Path)
    a=p.parse_args()
    publish(a.raw,a.manifest)
