"""Exercise SLP controls and the editable matrix-vector example in Chromium."""
import argparse
import os
from pathlib import Path
import sys
import threading
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from playground.server import Inspector,make_server
from bench.boundary_bench import source


def test(compiler, executable, screenshots=None):
    program=source(32,2048)
    samples={name:(ROOT/'examples'/f'{name}.ax').read_text() for name in ('mean','parallel','fit','matvec')}
    adapter=Inspector(compiler,samples)
    server=make_server(adapter,0)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    url=f'http://127.0.0.1:{server.server_port}'
    try:
        with sync_playwright() as p:
            env=dict(os.environ)
            if 'AXIOM_BROWSER_LIBRARY_PATH' in env:
                env['LD_LIBRARY_PATH']=env['AXIOM_BROWSER_LIBRARY_PATH']
            browser=p.chromium.launch(executable_path=executable,headless=True,env=env)
            print('Browser:',browser.version)
            page=browser.new_page(viewport={'width':1280,'height':850})
            requests=[];errors=[]
            page.on('pageerror',lambda err:errors.append(str(err)))
            page.on('request',lambda req:requests.append(req.url))
            page.goto(url)
            expect(page.locator('#source')).to_have_value(samples['mean'])
            expect(page.locator('#slp')).to_be_disabled()
            def inspect():
                page.locator('#inspect').click()
                expect(page.locator('#inspect')).to_be_enabled(timeout=20000)
                expect(page.locator('#status')).to_have_text('Verified compiler output')
                return page.locator('#raw').text_content()
            def actual(mode,slp,policy='default'):
                r=adapter.inspect(dict(source=program,mode=mode,route='graph',level=3,
                                       passes='both',unroll=policy,slp=slp))
                assert r['ok'],r['error']
                return r['output']
            page.locator('#example').select_option('matvec')
            expect(page.locator('#source')).to_have_value(samples['matvec'])
            page.locator('#mode').select_option('check')
            inspect()
            edited=samples['matvec'].replace('x[1] = 0.0;','x[1] = 3.0;')
            assert edited!=samples['matvec']
            page.locator('#source').fill(edited)
            inspect()
            page.locator('#reset').click()
            expect(page.locator('#source')).to_have_value(samples['matvec'])
            print('PASS matrix-vector example load, edited source check and reset')
            page.locator('#source').fill(program)
            page.locator('#mode').select_option('llvm')
            page.locator('#level').select_option('1')
            expect(page.locator('#slp')).to_be_disabled()
            page.locator('#level').select_option('3')
            expect(page.locator('#slp')).to_be_enabled()
            page.locator('#passes').select_option('both')
            before=inspect();assert before==actual('llvm',False)
            page.locator('#slp').select_option('on')
            expect(page.locator('#raw')).not_to_be_visible()
            after=inspect();assert after==actual('llvm',True) and before!=after
            page.locator('#mode').select_option('asm')
            page.locator('#unroll').select_option('late')
            assert inspect()==actual('asm',True,'late')
            print('PASS exact default and SLP LLVM, combined late-unroll assembly, stale output clearing')
            page.locator('#route').select_option('direct')
            expect(page.locator('#slp')).to_be_disabled()
            expect(page.locator('#slp')).to_have_value('default')
            inspect()
            page.locator('#route').select_option('graph')
            page.locator('#slp').select_option('on')
            page.locator('#level').select_option('1')
            expect(page.locator('#slp')).to_be_disabled()
            expect(page.locator('#slp')).to_have_value('default')
            inspect()
            page.locator('#level').select_option('2')
            page.locator('#slp').select_option('on')
            page.locator('#mode').select_option('graph')
            expect(page.locator('#slp')).to_be_disabled()
            expect(page.locator('#slp')).to_have_value('default')
            inspect()
            print('PASS incompatible route, level and view reset SLP without breaking ordinary inspection')
            page.set_viewport_size({'width':390,'height':844})
            page.locator('#mode').select_option('asm')
            page.locator('#level').select_option('3')
            page.locator('#slp').select_option('on')
            inspect()
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
            expect(page.locator('#slp')).to_be_visible()
            assert not errors,errors
            assert all(req.startswith(url+'/') for req in requests),requests
            if screenshots:
                screenshots.mkdir(parents=True,exist_ok=True)
                page.screenshot(path=screenshots/'slp-mobile.png',full_page=True)
                page.set_viewport_size({'width':1280,'height':850})
                page.evaluate('window.scrollTo(0,0)')
                page.screenshot(path=screenshots/'slp-desktop.png')
            print('PASS 390 px SLP controls; no page errors or external requests')
            browser.close()
    finally:
        server.shutdown();server.server_close();thread.join(5)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('compiler',type=Path)
    p.add_argument('--chromium')
    p.add_argument('--screenshots',type=Path)
    args=p.parse_args()
    test(args.compiler.resolve(),args.chromium,args.screenshots)
