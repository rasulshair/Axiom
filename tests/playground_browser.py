"""Optional real-browser workflow; requires Playwright and a local Chromium."""
import argparse
import os
from pathlib import Path
import sys
import threading
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from playground.server import Inspector, make_server

def test(compiler, executable, screenshots):
    samples = {name:(ROOT/'examples'/f'{name}.ax').read_text()
               for name in ('mean','parallel','fit')}
    server = make_server(Inspector(compiler, samples),0)
    thread = threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    url = f'http://127.0.0.1:{server.server_port}'
    try:
        with sync_playwright() as p:
            env=dict(os.environ)
            if 'AXIOM_BROWSER_LIBRARY_PATH' in env:
                env['LD_LIBRARY_PATH']=env['AXIOM_BROWSER_LIBRARY_PATH']
            browser = p.chromium.launch(executable_path=executable,headless=True,env=env)
            print('Browser:',browser.version)
            page = browser.new_page(viewport={'width':1280,'height':850})
            errors=[]; requests=[]
            page.on('pageerror',lambda err:errors.append(str(err)))
            page.on('request',lambda req:requests.append(req.url))
            page.goto(url)
            expect(page.locator('#source')).to_have_value(samples['mean'])
            page.locator('#example').select_option('parallel')
            expect(page.locator('#source')).to_have_value(samples['parallel'])
            def inspect():
                page.locator('#inspect').click()
                expect(page.locator('#inspect')).to_be_enabled(timeout=20000)
            inspect()
            expect(page.locator('#status')).to_have_text('Verified compiler output')
            expect(page.locator('#graph')).to_be_visible()
            expect(page.locator('#edge-list')).to_contain_text('bb2 → bb1 · back')
            expect(page.locator('#edge-list')).to_contain_text('bb1 → bb2 · true')
            assert page.locator('#edges').evaluate('(c)=>c.getContext("2d").getImageData(0,0,c.width,c.height).data.some((v,i)=>i%4===3&&v>0)')
            page.locator('.instruction').filter(has_text='array_store').first.click()
            expect(page.locator('#position')).to_have_text('Line 3, column 9')
            assert page.locator('#source').evaluate('(s)=>s.value.slice(s.selectionStart,s.selectionEnd)') == 'o'
            if screenshots:
                screenshots.mkdir(parents=True,exist_ok=True)
                page.screenshot(path=str(screenshots/'desktop.png'))
            print('PASS real graph edges, drawn canvas, instruction-to-source navigation')

            page.locator('#source').fill('fn main()->i64{let mut x=1;x=2;return x;}')
            expect(page.locator('#graph')).not_to_be_visible()
            inspect(); before=page.locator('#instructions').inner_text()
            page.locator('#passes').select_option('both');inspect()
            assert before!=page.locator('#instructions').inner_text()
            page.locator('#mode').select_option('llvm');inspect()
            expect(page.locator('#raw')).to_contain_text('define')
            page.locator('#route').select_option('direct')
            expect(page.locator('#passes')).to_be_disabled()
            inspect();expect(page.locator('#raw')).to_contain_text('define')
            page.locator('#mode').select_option('asm');page.locator('#level').select_option('3');inspect()
            expect(page.locator('#raw')).to_contain_text('main')
            print('PASS editable source, before/after Axiom passes, direct and graph LLVM, assembly')

            page.locator('#source').fill('fn main()->i64 { return true; }')
            page.locator('#mode').select_option('graph');inspect()
            expect(page.locator('#status')).to_have_text('Inspection failed')
            expect(page.locator('#diagnostics')).to_contain_text('expected i64, got bool')
            expect(page.locator('#graph')).not_to_be_visible()
            page.locator('.diagnostic').first.click()
            expect(page.locator('#position')).to_have_text('Line 1, column 25')
            assert page.locator('#source').evaluate('(s)=>s.value.slice(s.selectionStart,s.selectionEnd)')=='t'
            page.locator('#reset').click();inspect()
            expect(page.locator('#status')).to_have_text('Verified compiler output')
            print('PASS diagnostic source mapping and recovery after malformed input')

            page.set_viewport_size({'width':390,'height':844})
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
            expect(page.locator('#graph')).to_be_visible()
            if screenshots:page.screenshot(path=str(screenshots/'mobile.png'),full_page=True)
            assert not errors,errors
            assert all(req.startswith(url+'/') for req in requests),requests
            print('PASS 390 px responsive layout; no page errors or external requests')
            browser.close()
    finally:
        server.shutdown();server.server_close();thread.join(5)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler',type=Path)
    parser.add_argument('--chromium')
    parser.add_argument('--screenshots',type=Path)
    args=parser.parse_args()
    test(args.compiler.resolve(),args.chromium,args.screenshots)
