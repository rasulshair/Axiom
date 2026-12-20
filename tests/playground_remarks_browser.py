"""Exercise source-located optimization remarks in the actual local browser."""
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


def test(compiler, executable):
    program=source(32,2048)
    examples={name:(ROOT/'examples'/f'{name}.ax').read_text()
              for name in ('mean','parallel','fit','matvec')}
    adapter=Inspector(compiler,examples)
    server=make_server(adapter,0)
    thread=threading.Thread(target=server.serve_forever,daemon=True)
    thread.start()
    url=f'http://127.0.0.1:{server.server_port}'
    try:
        with sync_playwright() as p:
            env=dict(os.environ)
            if 'AXIOM_BROWSER_LIBRARY_PATH' in env:
                env['LD_LIBRARY_PATH']=env['AXIOM_BROWSER_LIBRARY_PATH']
            browser=p.chromium.launch(executable_path=executable,headless=True,env=env)
            print('Browser:',browser.version)
            page=browser.new_page(viewport={'width':1280,'height':850})
            errors,requests=[],[]
            page.on('pageerror',lambda e:errors.append(str(e)))
            page.on('request',lambda r:requests.append(r.url))
            page.goto(url)
            expect(page.locator('#source')).to_have_value(examples['mean'])
            expect(page.locator('#remarks')).to_be_disabled()
            page.locator('#source').fill(program)
            page.locator('#mode').select_option('llvm')
            expect(page.locator('#remarks')).to_be_disabled()
            page.locator('#level').select_option('3')
            expect(page.locator('#remarks')).to_be_enabled()
            page.locator('#passes').select_option('both')

            def inspect():
                page.locator('#inspect').click()
                expect(page.locator('#inspect')).to_be_enabled(timeout=20000)
                expect(page.locator('#status')).to_have_text('Verified compiler output')
                return page.locator('#raw').text_content()

            plain=inspect()
            expect(page.locator('#opt-remarks')).to_be_hidden()
            page.locator('#remarks').select_option('on')
            expect(page.locator('#raw')).to_be_hidden()
            assert inspect()==plain
            expected=adapter.inspect(dict(source=program,mode='llvm',route='graph',
                                          level=3,passes='both',remarks=True))
            assert expected['ok'] and expected['output']==plain
            assert page.locator('#remark-list .remark').count()==len(expected['remarks'])
            kernel=page.locator('button.remark').filter(has_text='CantReorderFPOps:').first
            expect(kernel).to_contain_text('playground.ax:2:38')
            kernel.click()
            expect(page.locator('#position')).to_have_text('Line 2, column 38')
            page.locator('button.remark').filter(has_text='playground.ax:7:9').first.click()
            expect(page.locator('#position')).to_have_text('Line 7, column 9')
            expect(page.locator('#diagnostics')).to_be_hidden()
            page.locator('#slp').select_option('on')
            inspect()
            unavailable=page.locator('div.remark').filter(has_text='[source unavailable]').first
            expect(unavailable).to_contain_text('No navigable source location')
            expect(page.locator('button.remark').filter(has_text='[source unavailable]')).to_have_count(0)
            page.locator('#slp').select_option('default')
            print('PASS separate located remarks, exact LLVM, kernel and initialization source navigation, non-navigable SLP remark')
            page.locator('#mode').select_option('asm')
            expect(page.locator('#opt-remarks')).to_be_hidden()
            inspect()
            for route in ('graph','direct'):
                page.locator('#route').select_option(route)
                got=inspect()
                expected=adapter.inspect(dict(source=program,mode='asm',route=route,level=3,
                                              passes='both' if route=='graph' else 'none',remarks=False))
                assert expected['ok'] and got==expected['output']
            page.locator('#level').select_option('0')
            expect(page.locator('#remarks')).to_be_disabled()
            expect(page.locator('#remarks')).to_have_value('off')
            expect(page.locator('#opt-remarks')).to_be_hidden()
            inspect()
            page.locator('#level').select_option('3')
            page.locator('#remarks').select_option('on')
            page.locator('#source').fill('fn main()->i64{return 0;}')
            inspect()
            expect(page.locator('#remark-list')).to_have_text('No vectorization remarks emitted.')
            page.locator('#mode').select_option('graph')
            expect(page.locator('#remarks')).to_be_disabled()
            expect(page.locator('#remarks')).to_have_value('off')
            expect(page.locator('#opt-remarks')).to_be_hidden()
            inspect()
            print('PASS exact assembly for both routes, option resets, empty remarks and stale result clearing')
            page.set_viewport_size({'width':390,'height':844})
            page.locator('#source').fill(program)
            page.locator('#mode').select_option('llvm')
            page.locator('#remarks').select_option('on')
            inspect()
            expect(page.locator('#opt-remarks')).to_be_visible()
            assert page.evaluate('document.documentElement.scrollWidth <= window.innerWidth')
            assert not errors,errors
            assert all(req.startswith(url+'/') for req in requests),requests
            print('PASS 390 px located remarks; no page errors or external requests')
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(5)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('compiler',type=Path)
    p.add_argument('--chromium')
    args=p.parse_args()
    test(args.compiler.resolve(),args.chromium)
