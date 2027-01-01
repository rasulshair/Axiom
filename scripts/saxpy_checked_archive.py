"""Losslessly partition native timing evidence into reviewable UTF-8 JSON chunks."""
from copy import deepcopy
import gzip
import json
from pathlib import Path

from boundary_bench import digest
from saxpy_checked_composition import CASES


def encoded(value):
    return (json.dumps(value,separators=(',',':'))+'\n').encode()


def stem(key):
    n,repeated,level=key
    return f'{n}-{"repeat" if repeated else "natural"}-O{level}'


def key(row):
    return row['n'],row['repeated'],row['level']


def publish(raw, manifest_path):
    """Write exact JSON content without opaque compression or duplicate code."""
    data=json.loads(gzip.decompress(raw.read_bytes()))
    if manifest_path.exists():
        raise FileExistsError(manifest_path)
    folder=manifest_path.with_suffix('')
    folder.mkdir()
    manifest={k:v for k,v in data.items() if k not in ('cases','observations')}
    manifest['raw_json_sha256']=digest(encoded(data))
    manifest['chunks']=[]
    for original in data['cases']:
        case=deepcopy(original)
        k=key(case)
        artifacts={'llvm':{},'asm':{}}
        for mode in case['modes']:
            for kind in artifacts:
                value=mode[kind]
                text,sha=value['text'],value['sha256']
                if digest(text.encode())!=sha:
                    raise ValueError('code artifact hash')
                artifacts[kind][sha]=text
                mode[kind]=sha
        records={'case':dict(case=case,observations=[r for r in data['observations'] if key(r)==k]),
                 **artifacts}
        chunk=dict(n=k[0],repeated=k[1],level=k[2],files={})
        for name,value in records.items():
            path=folder/f'{stem(k)}-{name}.json'
            body=encoded(value)
            with path.open('xb') as out: out.write(body)
            chunk['files'][name]=dict(name=path.name,sha256=digest(body))
        manifest['chunks'].append(chunk)
    with manifest_path.open('xb') as out: out.write(encoded(manifest))
    # Reconstruction must preserve the full input, including actual raw output.
    if encoded(load(manifest_path))!=encoded(data):
        raise ValueError('partition is not lossless')


def load(path):
    manifest=json.loads(path.read_bytes())
    folder=path.with_suffix('')
    chunks=manifest['chunks']
    if [key(c) for c in chunks]!=list(CASES):
        raise ValueError('checked SAXPY archive: chunk inventory')
    result={k:v for k,v in manifest.items() if k not in ('raw_json_sha256','chunks')}
    result['cases']=[]
    result['observations']=[]
    for chunk in chunks:
        k=key(chunk)
        files=chunk['files']
        if files.keys()!={'case','llvm','asm'}:
            raise ValueError('checked SAXPY archive: chunk files')
        values={}
        for kind,entry in files.items():
            expected_name=f'{stem(k)}-{kind}.json'
            if entry['name']!=expected_name:
                raise ValueError('checked SAXPY archive: unexpected chunk path')
            raw=(folder/expected_name).read_bytes()
            if digest(raw)!=entry['sha256']:
                raise ValueError('checked SAXPY archive: chunk digest')
            values[kind]=json.loads(raw)
        case=values['case']['case']
        observations=values['case']['observations']
        if key(case)!=k or any(key(r)!=k for r in observations):
            raise ValueError('checked SAXPY archive: mismatched chunk')
        used={'llvm':set(),'asm':set()}
        for mode in case['modes']:
            for kind in used:
                sha=mode[kind]
                text=values[kind][sha]
                if digest(text.encode())!=sha:
                    raise ValueError('checked SAXPY archive: code digest')
                mode[kind]=dict(text=text,sha256=sha)
                used[kind].add(sha)
        if any(used[kind]!=values[kind].keys() for kind in used):
            raise ValueError('checked SAXPY archive: unused code artifact')
        result['cases'].append(case)
        result['observations']+=observations
    result['observations'].sort(key=lambda r:(r['round'],r['position']))
    if digest(encoded(result))!=manifest['raw_json_sha256']:
        raise ValueError('checked SAXPY archive: reconstructed raw digest')
    return result


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('raw',type=Path)
    p.add_argument('manifest',type=Path)
    args=p.parse_args()
    publish(args.raw,args.manifest)
