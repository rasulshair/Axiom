"""Exercise the real local viewer's editable population-variance example."""
import argparse
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import select
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from playground_clean import source_paths


def run(compiler, chromium):
    from playwright.sync_api import sync_playwright, expect
    program = (ROOT/'examples/variance.ax').read_text()
    edited = program.replace('values[3] = 1000000000007.0;','values[3] = 1000000000011.0;')
    assert edited != program
    proc = subprocess.Popen([sys.executable,'-m','playground.server','--compiler',str(compiler),'--port','0'],
                            cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    observations, errors, requests = [], [], []
    try:
        if not select.select([proc.stdout],[],[],10)[0]:
            raise TimeoutError('local viewer did not start')
        url = proc.stdout.readline().strip().split()[-1]
        assert url.startswith('http://127.0.0.1:')
        with tempfile.TemporaryDirectory(prefix='axiom variance browser ') as tmp, sync_playwright() as p:
            env=dict(os.environ)
            if 'AXIOM_BROWSER_LIBRARY_PATH' in env:
                env['LD_LIBRARY_PATH']=env['AXIOM_BROWSER_LIBRARY_PATH']
            browser=p.chromium.launch(executable_path=chromium,headless=True,env=env)
            version=browser.version
            page=browser.new_page(viewport={'width':1280,'height':850},accept_downloads=True)
            page.on('pageerror',lambda err:errors.append(str(err)))
            page.on('request',lambda req:requests.append(req.url))
            page.goto(url)
            expect(page.locator('#inspect')).to_be_enabled()
            examples = page.locator('#example option').evaluate_all('(options)=>options.map(o=>o.value)')
            available = 'variance' in examples
            if available:
                page.locator('#example').select_option('variance')
                expect(page.locator('#source')).to_have_value(program)
                page.locator('#inspect').click()
                expect(page.locator('#status')).to_have_text('Verified compiler output',timeout=20000)
                expect(page.locator('#graph')).to_be_visible()
                page.locator('#function').select_option(label='summarize → void')
                expect(page.locator('#edge-list .edge.back').first).to_be_visible()
                instructions = page.locator('#instructions .instruction')
                assert instructions.count()>0
                graph_text = page.locator('#instructions').inner_text()
                assert 'f64' in graph_text and 'store' in graph_text
                page.locator('#mode').select_option('llvm')
                page.locator('#level').select_option('3')
                page.locator('#passes').select_option('both')
                for name,source,readings in (('original',program,[1000000000001,1000000000003,1000000000005,1000000000007]),
                                             ('edited',edited,[1000000000001,1000000000003,1000000000005,1000000000011])):
                    page.locator('#source').fill(source)
                    page.locator('#inspect').click()
                    expect(page.locator('#status')).to_have_text('Verified compiler output',timeout=20000)
                    llvm = page.locator('#raw').text_content()
                    assert 'define' in llvm and 'ax_print_f64' in llvm
                    mean = Fraction(sum(readings),len(readings))
                    variance = sum((Fraction(x)-mean)**2 for x in readings)/len(readings)
                    assert mean.denominator==variance.denominator==1
                    expect_stdout=f'{mean.numerator}\n{variance.numerator}\n'
                    with page.expect_download(timeout=10000) as event:
                        page.locator('#download-source').click()
                    saved=Path(tmp)/(name+' variance.ax')
                    event.value.save_as(saved)
                    assert saved.read_bytes()==source.encode()
                    runs=[]
                    for flags in (['-O3'],['-O3','--via-ir','--ir-cprop','--ir-dse']):
                        native=subprocess.run([ROOT/'axiom','run',str(saved),*flags],cwd=tmp,
                                              env=dict(os.environ,AXIOM_AXC=str(compiler)),capture_output=True,
                                              text=True,timeout=60,check=True)
                        assert native.stdout==expect_stdout and not native.stderr
                        runs.append(dict(flags=flags,stdout=native.stdout,stderr=native.stderr,exit=native.returncode))
                    observations.append(dict(case=name,source_sha256=hashlib.sha256(source.encode()).hexdigest(),
                                             llvm_sha256=hashlib.sha256(llvm.encode()).hexdigest(),
                                             expected=expect_stdout,runs=runs))
                page.set_viewport_size(dict(width=390,height=844))
                page.locator('#reset').click()
                expect(page.locator('#source')).to_have_value(program)
                assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth+1')
            browser.close()
    finally:
        proc.terminate()
        proc.wait(10)
    files=sorted(set(source_paths())|{'tests/playground_variance_browser.py','examples/variance.ax'})
    digest=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
    return dict(browser=version,compiler_sha256=digest(compiler),source_hashes={f:digest(ROOT/f) for f in files},
                examples=examples,available=available,observations=observations,
                external_requests=sum(not r.startswith(url+'/') for r in requests),page_errors=errors)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--chromium')
    args=parser.parse_args()
    if args.output.exists():raise FileExistsError(args.output)
    record=run(args.compiler.resolve(),args.chromium)
    args.output.write_text(json.dumps(record,indent=2)+'\n')
    print('Browser:',record['browser'])
    if not record['available'] or record['external_requests'] or record['page_errors']:
        sys.exit('FAIL variance example unavailable or browser failed')
    print('PASS real local variance example, inspectable loop, exact original and edited native results, narrow reset')
