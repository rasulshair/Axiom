"""Download exact edited local source, then compile and run it outside the viewer."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from playground.server import Inspector, make_server
from playground_clean import source_paths


def run(compiler, chromium):
    from playwright.sync_api import sync_playwright, expect
    samples = {name:(ROOT/'examples'/f'{name}.ax').read_text() for name in ('mean','parallel','fit','matvec')}
    adapter = Inspector(compiler,samples)
    server = make_server(adapter,0)
    thread = threading.Thread(target=server.serve_forever,daemon=True)
    thread.start()
    url = f'http://127.0.0.1:{server.server_port}'
    observations, errors, requests = [], [], []
    edited = '// Editable numerical example — café 🙂\n'+samples['matvec'].replace('x[1] = 0.0;','x[1] = 3.0;')
    assert edited != samples['matvec']
    try:
        with tempfile.TemporaryDirectory(prefix='axiom saved source ') as tmp, sync_playwright() as p:
            env = dict(os.environ)
            if 'AXIOM_BROWSER_LIBRARY_PATH' in env:
                env['LD_LIBRARY_PATH'] = env['AXIOM_BROWSER_LIBRARY_PATH']
            browser = p.chromium.launch(executable_path=chromium,headless=True,env=env)
            version = browser.version
            page = browser.new_page(accept_downloads=True)
            page.on('pageerror',lambda err:errors.append(str(err)))
            page.on('request',lambda req:requests.append(req.url))
            for width,height in ((1280,850),(390,844)):
                page.set_viewport_size(dict(width=width,height=height))
                page.goto(url)
                expect(page.locator('#inspect')).to_be_enabled()
                page.locator('#example').select_option('matvec')
                expect(page.locator('#source')).to_have_value(samples['matvec'])
                page.locator('#source').fill(edited)
                page.locator('#mode').select_option('llvm')
                page.locator('#route').select_option('graph')
                page.locator('#level').select_option('3')
                page.locator('#passes').select_option('both')
                page.locator('#inspect').click()
                expect(page.locator('#inspect')).to_be_enabled(timeout=20000)
                expect(page.locator('#status')).to_have_text('Verified compiler output')
                before = page.locator('#raw').text_content()
                assert before == adapter.inspect(dict(source=edited,mode='llvm',route='graph',level=3,passes='both'))['output']
                button = page.locator('#download-source')
                record = dict(width=width,height=height,available=button.count()==1,
                              source_sha256=hashlib.sha256(edited.encode()).hexdigest(),
                              inspected_output_sha256=hashlib.sha256(before.encode()).hexdigest())
                if record['available']:
                    expect(button).to_be_enabled()
                    b = button.bounding_box()
                    assert b and b['x'] >= 0 and b['x']+b['width'] <= width+1
                    count_before = len(requests)
                    with page.expect_download(timeout=10000) as download_info:
                        button.click()
                    download = download_info.value
                    saved = Path(tmp)/f'edited {width}.ax'
                    download.save_as(saved)
                    # Compare exact UTF-8 bytes, including comments and final newline.
                    data = saved.read_bytes()
                    assert data == edited.encode() and page.locator('#source').input_value()==edited
                    assert page.locator('#raw').text_content()==before
                    expect(page.locator('#status')).to_have_text('Verified compiler output')
                    assert len(requests)==count_before
                    runs = []
                    for flags in (['-O3'],['-O3','--via-ir','--ir-cprop','--ir-dse','--ir-slp']):
                        result = subprocess.run([ROOT/'axiom','run',str(saved),*flags],cwd=tmp,
                                                env=dict(os.environ,AXIOM_AXC=str(compiler)),capture_output=True,
                                                text=True,timeout=60,check=True)
                        assert result.stdout=='12\n32\n52\n' and not result.stderr
                        runs.append(dict(flags=flags,stdout=result.stdout,stderr=result.stderr,exit=result.returncode))
                    record.update(filename=download.suggested_filename,download_sha256=hashlib.sha256(data).hexdigest(),
                                  download_bytes=len(data),requests_during_download=len(requests)-count_before,runs=runs)
                    page.locator('#reset').click()
                    expect(page.locator('#source')).to_have_value(samples['matvec'])
                    assert saved.read_bytes()==data
                    record['reset_preserved_download']=True
                observations.append(record)
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(5)
    digest = lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
    files = sorted(set(source_paths())|{'tests/playground_download_browser.py'})
    return dict(browser=version,compiler_sha256=digest(compiler),
                source_hashes={name:digest(ROOT/name) for name in files},observations=observations,
                external_requests=sum(not r.startswith(url+'/') for r in requests),page_errors=errors)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--chromium')
    args=parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    record=run(args.compiler.resolve(),args.chromium)
    args.output.write_text(json.dumps(record,indent=2)+'\n')
    print('Browser:',record['browser'])
    for r in record['observations']:
        print(r['width'], 'PASS exact download and native output' if r['available'] else 'FAIL no source download')
    if record['page_errors'] or record['external_requests'] or not all(r['available'] for r in record['observations']):
        sys.exit('FAIL source download unavailable')
    print('PASS source stays local and exact edited numerical output is reproducible')
