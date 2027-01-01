"""Lossless reconstruction and independent validation of measured broad controls."""
import gzip
import json
from pathlib import Path
from statistics import median

from boundary_bench import ACCEPTED,digest,parse_output
from late_cleanup_breadth import CASES,FAMILIES,LEVELS,MODES,ROUNDS,SAFETIES,SOURCES,flags,order,spec
from saxpy_checked_archive import encoded
from saxpy_store_evidence import sha


def need(condition,detail):
    if not condition:raise ValueError('late-clean breadth: '+detail)


def key(row):return row['family'],tuple(row['args'])


def name(k):return k[0]+'-'+'-'.join(map(str,k[1]))+'.json'


def publish(raw,path):
    data=json.loads(gzip.decompress(raw.read_bytes()))
    folder=path.with_suffix('')
    if path.exists():raise FileExistsError(path)
    folder.mkdir()
    manifest={k:v for k,v in data.items() if k not in ('cases','observations')}
    manifest.update(raw_json_sha256=digest(encoded(data)),chunks=[])
    for c in data['cases']:
        k=key(c)
        content=encoded(dict(case=c,observations=[r for r in data['observations'] if key(r)==k]))
        filename=name(k)
        with (folder/filename).open('xb') as out:out.write(content)
        manifest['chunks'].append(dict(family=k[0],args=k[1],name=filename,sha256=digest(content)))
    with path.open('xb') as out:out.write(encoded(manifest))
    need(encoded(load(path))==encoded(data),'lossless partition')


def load(path):
    manifest=json.loads(path.read_bytes())
    need([key(c) for c in manifest['chunks']]==list(CASES),'chunk inventory')
    result={k:v for k,v in manifest.items() if k not in ('chunks','raw_json_sha256')}
    result.update(cases=[],observations=[])
    for chunk in manifest['chunks']:
        k=key(chunk)
        need(chunk['name']==name(k),'chunk path')
        b=(path.with_suffix('')/name(k)).read_bytes()
        need(digest(b)==chunk['sha256'],'chunk digest')
        x=json.loads(b)
        need(key(x['case'])==k and all(key(r)==k for r in x['observations']),'chunk key')
        result['cases'].append(x['case'])
        result['observations']+=x['observations']
    result['observations'].sort(key=lambda r:(r['round'],r['position']))
    need(digest(encoded(result))==manifest['raw_json_sha256'],'reconstructed digest')
    return result


def validate(data,root=Path('.')):
    need(data.get('schema')==1 and data.get('accepted')==ACCEPTED
         and sha(data.get('compiler_revision'),40) and data.get('rounds')==ROUNDS
         and data.get('warmups')==1,'protocol')
    for k in ('compiler_sha256','reference_sha256','runtime_sha256','reference_runtime_sha256'):
        need(sha(data.get(k)),'tool digest')
    # Tie this follow-up to the already verified, published cleanup binary
    # instead of accepting any syntactically valid compiler hash.
    short=json.loads((root/'metrics/verification/saxpy-late-cleanup.json').read_bytes())
    checked=json.loads((root/'metrics/verification/saxpy-checked-composition.json').read_bytes())
    need(data['reference_sha256']==checked['reference_sha256']
         and data['compiler_revision']=='1136c0d2c10a1b1102fa1c567a3c7d043acd94f9'
         and data['compiler_sha256']==short['compiler_sha256']
         and data['runtime_sha256']==short['compiler_runtime_sha256']
         and data['reference_runtime_sha256']==short['baseline_runtime_sha256'],
         'published cleanup provenance')
    need(data.get('sources')=={p:digest((root/p).read_bytes()) for p in SOURCES},'source hashes')
    host=data['host']
    need(type(host.get('core')) is int and host['core'] in host.get('allowed_cpus',[])
         and bool(host.get('cpu')) and str(host.get('llvm','')).startswith('18.'),'host')
    need([key(c) for c in data['cases']]==list(CASES),'case inventory')
    suffixes={}; hashes={}
    for c in data['cases']:
        family,args=key(c);program,oracle,cpp,defines=spec(family,args)
        need(c['source_sha256']==digest(program.encode()) and c['expected_sha256']==digest(oracle)
             and c['cpp_sha256']==digest((root/cpp).read_bytes()),'source or oracle hash')
        suffix=c['actual_output'].encode('ascii')
        need(suffix==oracle,'full output suffix')
        suffixes[family,args]=suffix
        need([(m['level'],m['mode']) for m in c['modes']]==[(l,m) for l in LEVELS for m in MODES],'mode inventory')
        for m in c['modes']:
            l,mode=m['level'],m['mode']
            need(m['flags']==flags(l,mode,defines) and all(sha(m[h]) for h in ('binary_sha256','llvm_sha256','asm_sha256')),
                 'flags or code digest')
            hashes[family,args,l,mode]=m['binary_sha256']
    planned=[(r,i,*x) for r in range(-1,ROUNDS) for i,x in enumerate(order(r))]
    need([(r['round'],r['position'],*key(r),r['level'],r['mode']) for r in data['observations']]==planned,
         'sample inventory/order')
    samples={(*k,l,m):[] for k in CASES for l in LEVELS for m in MODES}
    for r in data['observations']:
        k=key(r);l,mode=r['level'],r['mode']
        need(type(r['returncode']) is int and r['returncode']==0 and r['stderr']==''
             and type(r['wall_ns']) is int and r['wall_ns']>0,'native process')
        try:
            out=r['timer'].encode('ascii')+b'\n'+suffixes[k]
            time=parse_output(out,suffixes[k])
        except (ValueError,UnicodeError,AttributeError) as e:raise ValueError('late-clean breadth: timing/output') from e
        need(digest(out)==r['stdout_sha256'] and time==r['kernel_seconds'],'stdout hash/time')
        if r['round']>=0:samples[*k,l,mode].append(float(time))
    result={}
    for k in CASES:
        for l in LEVELS:
            for s in SAFETIES:
                modes=('cpp',*(f'{f}:{s}' for f in FAMILIES))
                t={m:samples[*k,l,m] for m in modes}
                ratios=[b/a for a,b in zip(t['late:'+s],t['clean:'+s])]
                result[*k,l,s]=dict(medians={m:median(v) for m,v in t.items()},
                    paired=(median(ratios),min(ratios),max(ratios)),
                    same=hashes[*k,l,'late:'+s]==hashes[*k,l,'clean:'+s],
                    baseline_same=hashes[*k,l,'accepted:'+s]==hashes[*k,l,'direct:'+s])
    return result


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('raw',type=Path);p.add_argument('manifest',type=Path)
    a=p.parse_args();publish(a.raw,a.manifest)
