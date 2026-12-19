"""Exercise explicit loop scheduling through the actual local viewer."""
import argparse
import os
from pathlib import Path
import sys
import threading
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from playground.server import Inspector, make_server
from bench.boundary_bench import source


def test(compiler, executable):
    program=source(32,2048)
    samples={name:(ROOT/'examples'/f'{name}.ax').read_text() for name in ('mean','parallel','fit')}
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
            errors=[]; requests=[]
            page.on('pageerror',lambda err:errors.append(str(err)))
            page.on('request',lambda req:requests.append(req.url))
            page.goto(url)
            expect(page.locator('#source')).to_have_value(samples['mean'])
            expect(page.locator('#unroll')).to_be_disabled()
            page.locator('#source').fill(program)
            page.locator('#mode').select_option('llvm')
            expect(page.locator('#unroll')).to_be_disabled()
            page.locator('#level').select_option('3')
            expect(page.locator('#unroll')).to_be_enabled()
            page.locator('#passes').select_option('both')
            def inspect():
                page.locator('#inspect').click()
                expect(page.locator('#inspect')).to_be_enabled(timeout=20000)
                expect(page.locator('#status')).to_have_text('Verified compiler output')
                return page.locator('#raw').text_content()
            def actual(mode,policy):
                r=adapter.inspect(dict(source=program,mode=mode,route='graph',level=3,
                                       passes='both',unroll=policy))
                assert r['ok'],r['error']
                return r['output']
            before=inspect();assert before==actual('llvm','default')
            page.locator('#unroll').select_option('late')
            expect(page.locator('#raw')).not_to_be_visible()
            after=inspect();assert after==actual('llvm','late') and before!=after
            page.locator('#mode').select_option('asm')
            page.locator('#unroll').select_option('none')
            assert inspect()==actual('asm','none')
            print('PASS exact default, late LLVM and disabled-ordinary assembly; stale output cleared')
            page.locator('#route').select_option('direct')
            expect(page.locator('#unroll')).to_be_disabled()
            expect(page.locator('#unroll')).to_have_value('default')
            inspect()
            page.locator('#route').select_option('graph')
            expect(page.locator('#unroll')).to_be_enabled()
            page.locator('#unroll').select_option('late')
            page.locator('#level').select_option('0')
            expect(page.locator('#unroll')).to_be_disabled()
            expect(page.locator('#unroll')).to_have_value('default')
            inspect()
            page.locator('#level').select_option('3')
            page.locator('#unroll').select_option('late')
            page.locator('#mode').select_option('check')
            expect(page.locator('#unroll')).to_be_disabled()
            expect(page.locator('#unroll')).to_have_value('default')
            inspect()
            print('PASS incompatible controls reset to default, valid source check')
            page.set_viewport_size({'width':390,'height':844})
            page.locator('#mode').select_option('asm')
            page.locator('#unroll').select_option('late')
            inspect()
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
            expect(page.locator('#unroll')).to_be_visible()
            assert not errors,errors
            assert all(req.startswith(url+'/') for req in requests),requests
            print('PASS 390 px layout; no page errors or external requests')
            browser.close()
    finally:
        server.shutdown();server.server_close();thread.join(5)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('compiler',type=Path)
    p.add_argument('--chromium')
    args=p.parse_args()
    test(args.compiler.resolve(),args.chromium)
