"""Smoke a built test-disabled checkout through the real launcher and HTTP server."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import select
import subprocess
import sys
from urllib.request import Request,urlopen

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from record_playground import SOURCES_V4
sys.path.insert(0,str(ROOT/'bench'))
from boundary_bench import source


def source_paths(root=ROOT):
    files=set(SOURCES_V4)|{'CMakeLists.txt','CMakePresets.json','axiom','tests/playground_clean.py','examples/variance.ax','examples/variance.out'}
    for folder in ('src','include','runtime'):
        files.update(p.relative_to(root).as_posix() for p in (root/folder).rglob('*') if p.is_file())
    return sorted(files)


def smoke(compiler):
    cache=compiler.parent/'CMakeCache.txt'
    if 'BUILD_TESTING:BOOL=OFF' not in cache.read_text():
        raise ValueError('use a test-disabled build')
    run=subprocess.run([ROOT/'axiom','run','examples/matvec.ax','-O3','--via-ir','--ir-slp'],
                       cwd=ROOT,env=dict(os.environ,AXIOM_AXC=str(compiler)),capture_output=True,text=True,check=True,timeout=60)
    if run.stderr or run.stdout!=(ROOT/'examples/matvec.out').read_text():
        raise ValueError('matrix-vector launcher mismatch')
    variance=subprocess.run([ROOT/'axiom','run','examples/variance.ax','-O3'],
                            cwd=ROOT,env=dict(os.environ,AXIOM_AXC=str(compiler)),capture_output=True,text=True,check=True,timeout=60)
    if variance.stderr or variance.stdout!=(ROOT/'examples/variance.out').read_text():
        raise ValueError('variance launcher mismatch')
    proc=subprocess.Popen([sys.executable,'-m','playground.server','--compiler',str(compiler),'--port','0'],
                          cwd=ROOT,text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    try:
        if not select.select([proc.stdout],[],[],10)[0]:
            raise TimeoutError("local viewer did not start")
        line=proc.stdout.readline().strip()
        url=line.split()[-1]
        assert re.fullmatch(r'http://127\.0\.0\.1:\d+',url)
        with urlopen(url,timeout=10) as response:html=response.read().decode()
        token=re.search(r'<meta name="axiom-session" content="([^"]+)"',html)[1]
        assert 'Matrix-vector product' in html and 'LLVM SLP (experimental)' in html
        with urlopen(url+'/api/examples',timeout=10) as response:examples=json.load(response)
        assert set(examples)=={'mean','fit','parallel','matvec','variance'}
        assert examples['variance']==(ROOT/'examples/variance.ax').read_text()
        assert examples['matvec']==(ROOT/'examples/matvec.ax').read_text()
        edited=examples['matvec'].replace('x[1] = 0.0;','x[1] = 3.0;')
        assert edited!=examples['matvec']
        payload=dict(source=edited,mode='llvm',route='graph',level=3,passes='both',slp=True)
        headers={'Content-Type':'application/json','Origin':url,'X-Axiom-Token':token}
        with urlopen(Request(url+'/api/inspect',data=json.dumps(payload).encode(),headers=headers),timeout=20) as response:
            result=json.load(response)
        assert result['ok'] and 'define' in result['output'] and not result['error']
        varied=examples['variance'].replace('values[3] = 1000000000007.0;','values[3] = 1000000000011.0;')
        assert varied!=examples['variance']
        payload=dict(source=varied,mode='llvm',route='graph',level=3,passes='both')
        with urlopen(Request(url+'/api/inspect',data=json.dumps(payload).encode(),headers=headers),timeout=20) as response:
            variance_ir=json.load(response)
        assert variance_ir['ok'] and 'ax_print_f64' in variance_ir['output'] and not variance_ir['error']
        # Exercise the real HTTP endpoint with the source-located remark mode.
        payload=dict(source=source(32,2048),mode='llvm',route='graph',level=3,passes='both')
        with urlopen(Request(url+'/api/inspect',data=json.dumps(payload).encode(),headers=headers),timeout=20) as response:
            baseline=json.load(response)
        with urlopen(Request(url+'/api/inspect',data=json.dumps(dict(payload,remarks=True)).encode(),headers=headers),timeout=20) as response:
            located=json.load(response)
        assert located['ok'] and not located['error'] and located['output']==baseline['output']
        anchors=sorted({(r['line'],r['column']) for r in located['remarks'] if r['line'] is not None})
        assert (2,38) in anchors and (7,9) in anchors

    finally:
        proc.terminate()
        proc.wait(10)
    print('PASS clean test-disabled checkout: five examples, edited matrix-vector and variance sources, SLP LLVM output, source-located remarks, loopback server')
    return dict(schema=3,os=platform.platform(),clang=subprocess.check_output(['clang++-18','--version'],text=True).splitlines()[0],
                llvm=subprocess.check_output(['llvm-config-18','--version'],text=True).strip(),
                compiler_sha256=hashlib.sha256(compiler.read_bytes()).hexdigest(),
                source_hashes={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in source_paths()},
                build_testing_off=True,stdout=run.stdout,variance_stdout=variance.stdout,
                variance_edited_output_sha256=hashlib.sha256(variance_ir['output'].encode()).hexdigest(),
                examples=sorted(examples),edited_output_sha256=hashlib.sha256(result['output'].encode()).hexdigest(),
                remarks_output_sha256=hashlib.sha256(located['output'].encode()).hexdigest(),
                remark_locations=anchors,server_log='PASS clean test-disabled checkout: five examples, edited matrix-vector and variance sources, SLP LLVM output, source-located remarks, loopback server')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler',type=Path);parser.add_argument('output',type=Path)
    args=parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    info=smoke(args.compiler.resolve())
    args.output.write_text(json.dumps(info,indent=2)+'\n')
