"""Check real long LLVM and assembly inspection stays locally scrollable."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import threading

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from playground.server import Inspector, make_server
from playground_clean import source_paths, source


def run(compiler, chromium):
    from playwright.sync_api import sync_playwright, expect
    adapter = Inspector(compiler, {name: (ROOT/'examples'/f'{name}.ax').read_text()
                                  for name in ('mean', 'parallel', 'fit', 'matvec')})
    program = '// leading comment\n'*100 + source(32, 2048)
    server = make_server(adapter, 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f'http://127.0.0.1:{server.server_port}'
    observations, errors, requests = [], [], []
    measure = '''() => {
      const editor = document.querySelector('#source');
      const output = document.querySelector('.result-scroll');
      const inspect = document.querySelector('#inspect');
      const viewport = document.documentElement.clientHeight;
      const b = inspect.getBoundingClientRect();
      return {viewport, documentHeight:document.documentElement.scrollHeight,
              editorHeight:editor.clientHeight, editorScrollHeight:editor.scrollHeight,
              outputHeight:output.clientHeight, outputScrollHeight:output.scrollHeight,
              controlTop:b.top, controlBottom:b.bottom, scrollY:window.scrollY};
    }'''
    try:
        with sync_playwright() as p:
            env = dict(os.environ)
            if 'AXIOM_BROWSER_LIBRARY_PATH' in env:
                env['LD_LIBRARY_PATH'] = env['AXIOM_BROWSER_LIBRARY_PATH']
            browser = p.chromium.launch(executable_path=chromium, headless=True, env=env)
            version = browser.version
            page = browser.new_page()
            page.on('pageerror', lambda err: errors.append(str(err)))
            page.on('request', lambda req: requests.append(req.url))
            for width, height in ((1280, 850), (1024, 768), (390, 844)):
                page.set_viewport_size(dict(width=width, height=height))
                page.goto(url)
                expect(page.locator('#inspect')).to_be_enabled()
                for mode, level in (('llvm', 3), ('asm', 0)):
                    page.locator('#mode').select_option(mode)
                    page.locator('#route').select_option('graph')
                    page.locator('#level').select_option(str(level))
                    page.locator('#passes').select_option('both')
                    if mode == 'llvm':
                        page.locator('#remarks').select_option('on')
                    page.locator('#source').fill(program)
                    page.evaluate('window.scrollTo(0,0)')
                    before = page.evaluate(measure)
                    page.locator('#inspect').click()
                    expect(page.locator('#inspect')).to_be_enabled(timeout=20000)
                    expect(page.locator('#status')).to_have_text('Verified compiler output')
                    expected = adapter.inspect(dict(source=program, mode=mode, route='graph', level=level,
                                                    passes='both', remarks=mode == 'llvm'))
                    actual = page.locator('#raw').text_content()
                    assert expected['ok'] and actual == expected['output'] and len(actual) > 3000, (mode, len(actual), len(expected['output']), actual == expected['output'])
                    page.evaluate('window.scrollTo(0,0)')
                    after = page.evaluate(measure)
                    scroll = page.locator('.result-scroll').evaluate('''(o) => {
                      o.scrollTop=o.scrollHeight;
                      return {offset:o.scrollTop, atEnd:Math.abs(o.scrollTop+o.clientHeight-o.scrollHeight)<=1};
                    }''')
                    remark = None
                    if mode == 'llvm':
                        target = page.locator('button.remark').filter(has_text='playground.ax:102:38').first
                        target.click()
                        expect(page.locator('#position')).to_have_text('Line 102, column 38')
                        remark = page.locator('#source').evaluate('''(s) => {
                          const st=getComputedStyle(s), rect=s.getBoundingClientRect();
                          const rowTop=parseFloat(st.paddingTop)+101*parseFloat(st.lineHeight);
                          const rowBottom=rowTop+parseFloat(st.lineHeight);
                          return {selected:s.value.slice(s.selectionStart,s.selectionEnd),
                                  scrollTop:s.scrollTop,clientHeight:s.clientHeight,rowTop,rowBottom,
                                  screenTop:rect.top+rowTop-s.scrollTop,
                                  screenBottom:rect.top+rowBottom-s.scrollTop};
                        }''')
                        assert remark['selected'] == '+'
                        remark['visible'] = (remark['rowTop'] >= remark['scrollTop']-1 and
                                             remark['rowBottom'] <= remark['scrollTop']+remark['clientHeight']+1 and
                                             remark['screenTop'] >= -1 and remark['screenBottom'] <= height+1)
                    assert page.locator('#source').input_value() == program
                    stable_editor = abs(after['editorHeight']-before['editorHeight']) <= 2
                    if width > 850:
                        bounded = (after['documentHeight'] <= height+48 and after['editorHeight'] <= height
                                   and after['controlTop'] >= 0 and after['controlBottom'] <= height)
                    else:
                        bounded = after['outputHeight'] <= 780 and after['editorHeight'] <= height
                    visible_output = after['outputHeight'] >= 120 and scroll['offset'] > 0 and scroll['atEnd']
                    observations.append(dict(width=width,height=height,mode=mode,level=level,
                                             before=before,after=after,scroll=scroll,output_bytes=len(actual.encode()),
                                             output_sha256=hashlib.sha256(actual.encode()).hexdigest(),
                                             stable_editor=stable_editor,bounded=bounded,visible_output=visible_output,remark=remark))
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(5)
    digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    files = sorted(set(source_paths()) | {'tests/playground_layout_browser.py', 'bench/boundary_bench.py'})
    return dict(browser=version, compiler_sha256=digest(compiler),
                source_hashes={name:digest(ROOT/name) for name in files}, observations=observations,
                external_requests=sum(not r.startswith(url+'/') for r in requests),page_errors=errors)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--chromium')
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    record = run(args.compiler.resolve(),args.chromium)
    args.output.write_text(json.dumps(record,indent=2)+'\n')
    print('Browser:',record['browser'])
    for row in record['observations']:
        print(row['mode'],row['width'],row['before']['editorHeight'],row['after']['editorHeight'],
              row['after']['documentHeight'],row['after']['outputHeight'],row['scroll']['offset'],
              'PASS' if all(row[k] for k in ('stable_editor','bounded','visible_output')) else 'FAIL')
    if record['page_errors'] or record['external_requests'] or not all(
           all(row[k] for k in ('stable_editor','bounded','visible_output')) and
           (row['remark'] is None or row['remark']['visible']) for row in record['observations']):
        sys.exit('FAIL inspection layout is unbounded')
    print('PASS all six long-output inspections remain bounded')
