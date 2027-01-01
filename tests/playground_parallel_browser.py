"""Exercise actual browser controls for read-only pass-selected proof inspection."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import select
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from playground_clean import source_paths

def digest(value):
    return hashlib.sha256(value).hexdigest()

def run(compiler, chromium, expect_fixed):
    from playwright.sync_api import sync_playwright, expect
    source = (ROOT/'examples/inspection/parallel_bound.ax').read_text()
    raw_header = 'parallel analysis (inspection only; no code generation)'
    chosen_header = 'parallel analysis (inspection only; no code generation; graph passes: cprop,dse)'
    bounds = 'serial: unproved fixed-shape bounds or same-index access'
    alias = 'serial: array ownership or read/write independence unproved'
    candidate = 'candidate, 17 elements; 0 read arrays, 1 write arrays'
    proc = subprocess.Popen([sys.executable,'-m','playground.server','--compiler',str(compiler),'--port','0'],
                            cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    observations, errors, requests = [], [], []
    try:
        if not select.select([proc.stdout],[],[],10)[0]:
            raise TimeoutError('local viewer did not start')
        url=proc.stdout.readline().strip().split()[-1]
        assert url.startswith('http://127.0.0.1:')
        with sync_playwright() as p:
            env=dict(os.environ)
            if 'AXIOM_BROWSER_LIBRARY_PATH' in env:
                env['LD_LIBRARY_PATH']=env['AXIOM_BROWSER_LIBRARY_PATH']
            elif 'LD_LIBRARY_PATH' in env:
                env.pop('LD_LIBRARY_PATH')
            browser=p.chromium.launch(executable_path=str(chromium),headless=True,env=env)
            version=browser.version
            page=browser.new_page(viewport={'width':1280,'height':850})
            page.on('pageerror',lambda err:errors.append(str(err)))
            page.on('request',lambda req:requests.append(req.url))
            page.goto(url)
            expect(page.locator('#inspect')).to_be_enabled()
            page.locator('#source').fill(source)
            page.locator('#mode').select_option('parallel')
            enabled=page.locator('#passes').is_enabled()
            assert enabled==expect_fixed, 'unexpected pass selector state'
            for selector in ('route','level','unroll','slp','remarks'):
                expect(page.locator('#'+selector)).to_be_disabled()
            def inspect(name,text,passes,header,proof):
                page.locator('#source').fill(text)
                if enabled:
                    page.locator('#passes').select_option(passes)
                page.locator('#inspect').click()
                expect(page.locator('#status')).to_have_text('Verified compiler output',timeout=20000)
                output=page.locator('#raw').text_content()
                assert output==header+'\nfn main @4:7 bb1: '+proof+'\n',output
                observations.append(dict(case=name,source_sha256=digest(text.encode()),passes=passes,output=output))
            inspect('raw',source,'none',raw_header,bounds)
            if enabled:
                inspect('proved',source,'both',chosen_header,candidate)
                inspect('alias',source.replace('a[i] = i as f64','a[i] = a[i]'),'both',chosen_header,alias)
                inspect('trap',source.replace('upper = 17','upper = 18'),'both',chosen_header,bounds)
                page.set_viewport_size(dict(width=390,height=844))
                assert page.evaluate('document.documentElement.scrollWidth<=window.innerWidth+1')
                page.locator('#mode').select_option('check')
                expect(page.locator('#passes')).to_be_disabled()
                page.locator('#inspect').click()
                expect(page.locator('#status')).to_have_text('Verified compiler output',timeout=20000)
            browser.close()
    finally:
        proc.terminate()
        try: proc.communicate(timeout=10)
        except subprocess.TimeoutExpired:proc.kill();proc.communicate()
    assert not errors and all(r.startswith(url+'/') or r==url for r in requests), (errors,requests)
    paths=set(source_paths(ROOT))|{'examples/inspection/parallel_bound.ax','tests/playground_parallel_browser.py'}
    return dict(schema=1,utc=datetime.now(timezone.utc).isoformat(),compiler_sha256=digest(Path(compiler).read_bytes()),
                chromium_sha256=digest(Path(chromium).read_bytes()),chromium_version=version,
                source_hashes={p:digest((ROOT/p).read_bytes()) for p in sorted(paths)},
                pass_selector_enabled=enabled,observations=observations,browser_errors=errors,
                loopback_only=True,narrow_check=enabled)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--chromium',type=Path,required=True)
    parser.add_argument('--expect-fixed',action='store_true')
    a=parser.parse_args()
    with a.output.open('x') as out:
        json.dump(run(a.compiler.resolve(),a.chromium.resolve(),a.expect_fixed),out,indent=2)
    print('PASS real browser: proof control state and exact raw/selected inspection output')
