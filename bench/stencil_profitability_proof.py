"""Recover exact proof graphs and reference output bodies for measured sources.

This is a correctness replay, not another benchmark; timer fields are ignored
after checking that they are valid finite, nonnegative values.
"""
import argparse
import gzip
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
import tempfile


def sha(data):
    return hashlib.sha256(data).hexdigest()


def locations(graph, op):
    return re.findall(r'\b'+op+r' .*?(@[0-9]+:[0-9]+)$',graph,re.M)


def require(condition,reason):
    if not condition:
        raise ValueError(reason)


def validate(shape_bytes,data):
    shape=json.loads(shape_bytes)
    require(data.get('shape_sha256')==sha(shape_bytes) and
            data.get('compiler_sha256')==shape['compiler_sha256'] and
            data.get('reference_sha256')==shape['reference_sha256'] and
            data.get('runtime_sha256')==shape['runtime_sha256'],'proof provenance')
    require([r['case'] for r in data['rows']]==[r['case'] for r in shape['rows']],'proof inventory')
    for source,row in zip(shape['rows'],data['rows']):
        require(row['source_sha256']==source['source_sha256'],'source hash')
        before,after=row['before'],row['after']
        require(sha(before.encode())==row['before_sha256'] and sha(after.encode())==row['after_sha256'],'graph hash')
        require(len(locations(before,'check_index dim=0'))==13 and
                locations(before,'check_index dim=0')==locations(after,'check_index dim=0'),'index preservation')
        sites=locations(before,'array_store')
        require(len(sites)==7 and sites[-2]=='@11:5' and
                locations(after,'array_store')==(sites[:-2]+sites[-1:] if source['graph_removed'] else sites),
                'exact removed store')
        calls=locations(before,'call_void sweep')
        require(len(calls)==2 and calls==locations(after,'call_void sweep'),'sweep preservation')
        require(source['graph_removed'] or before==after,'refusal changed graph')
        require([m['mode'] for m in row['references']]==['accepted','direct'],'reference inventory')
        for m, prior in zip(row['references'], source['native'][:2]):
            require(sha(m['body'].encode())==source['expected_sha256'] and
                    len(m['body'].splitlines())==source['n'] and m['binary_sha256']==prior['binary_sha256'],
                    'reference output or binary identity')
    return len(data['rows'])


def collect(shape_bytes,compiler,reference):
    shape=json.loads(shape_bytes)
    require(sha(compiler.read_bytes())==shape['compiler_sha256'] and
            sha(reference.read_bytes())==shape['reference_sha256'] and
            sha((compiler.parent/'libaxiom_rt.a').read_bytes())==shape['runtime_sha256'],'compiler/runtime provenance')
    result=dict(schema=1,shape_sha256=sha(shape_bytes),compiler_sha256=shape['compiler_sha256'],
                reference_sha256=shape['reference_sha256'],runtime_sha256=shape['runtime_sha256'],rows=[])
    with tempfile.TemporaryDirectory(prefix='axiom-stencil-proof-') as tmp:
        temp=Path(tmp)
        for source in shape['rows']:
            file=temp/(source['case']+'.ax')
            file.write_text(source['source'])
            row=dict(case=source['case'],source_sha256=source['source_sha256'],references=[])
            for enabled,key in [(False,'before'),(True,'after')]:
                flags=['--ir-array-rse'] if enabled else []
                p=subprocess.run([compiler,file.name,'--dump-ir',*flags],cwd=temp,
                                 capture_output=True,check=True,timeout=90)
                require(not p.stderr,'graph diagnostics')
                row[key]=p.stdout.decode()
                row[key+'_sha256']=sha(p.stdout)
            for mode,tool in [('accepted',reference),('direct',compiler)]:
                exe=temp/'native'
                p=subprocess.run([tool,file.name,'-O3','-o',exe],cwd=temp,capture_output=True,check=True,timeout=90)
                require(not p.stderr,'compile diagnostics')
                p=subprocess.run([exe],capture_output=True,check=True,timeout=90)
                timer,body=p.stdout.split(b'\n',1)
                require(not p.stderr and math.isfinite(float(timer)) and float(timer)>=0,'reference execution')
                row['references'].append(dict(mode=mode,binary_sha256=sha(exe.read_bytes()),body=body.decode()))
            result['rows'].append(row)
    validate(shape_bytes,result)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('shape',type=Path)
    parser.add_argument('--compiler',type=Path)
    parser.add_argument('--reference',type=Path)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--replay',action='store_true')
    args=parser.parse_args()
    shape=args.shape.read_bytes()
    if args.replay:
        print('Validated graph and reference rows:',validate(shape,json.loads(gzip.decompress(args.output.read_bytes()))))
    else:
        require(args.compiler and args.reference and not args.output.exists(),'choose compiler, reference, unused output')
        result=collect(shape,args.compiler.resolve(),args.reference.resolve())
        args.output.write_bytes(gzip.compress((json.dumps(result,indent=2)+'\n').encode(),mtime=0))
        print('Recorded exact graph pairs and reference bodies:',len(result['rows']))
