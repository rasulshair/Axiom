"""Verify that clicked diagnostic targets are revealed inside the real editor."""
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
from playground_clean import source_paths


def cases():
    # Distinct type errors on the first and last sections of a long edit.
    vertical = 'fn main()->i64 {\n  let x:i64=true;\n' + '  // ordinary comment\n'*100 + '  return true;\n}\n'
    yield 'vertical', vertical, (1, 0), ('t', 't')
    horizontal = 'fn main()->i64 {\n  let x:i64=true;\n  return ' + '1+'*110 + 'true;\n}\n'
    yield 'horizontal', horizontal, (1, 0), ('t', 't')
    # The last byte location follows a tab and Unicode comment, at EOF.
    eof = 'fn main()->i64 {\n\treturn 0; // ' + 'ordinary comment '*32 + 'café🙂'
    yield 'eof', eof, (0,), ('',)
    empty_eof = 'fn main()->i64 {\n  return ' + '1+'*110 + ';\n'
    yield 'empty-eof', empty_eof, (0, 1), (';', '')


def run(compiler, chromium):
    from playwright.sync_api import sync_playwright, expect
    adapter = Inspector(compiler, {name: (ROOT/'examples'/f'{name}.ax').read_text()
                                  for name in ('mean', 'parallel', 'fit', 'matvec')})
    server = make_server(adapter, 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f'http://127.0.0.1:{server.server_port}'
    observations, errors, requests = [], [], []
    # Independently measure the target with the real textarea font. ASCII
    # probes are fixed-width; the EOF probe must show the line's right edge.
    measure = '''(s) => {
      const style = getComputedStyle(s);
      const prefix = s.value.slice(0, s.selectionStart).split("\\n");
      const line = prefix.length;
      const font = document.createElement("canvas").getContext("2d");
      font.font = style.font;
      const rowTop = parseFloat(style.paddingTop)+(line-1)*parseFloat(style.lineHeight);
      const eof = s.selectionStart===s.value.length;
      const x = eof && prefix.at(-1).includes("café") ? s.scrollWidth-parseFloat(style.paddingRight)
                    : parseFloat(style.paddingLeft)+font.measureText(prefix.at(-1)).width;
      return {top:s.scrollTop,left:s.scrollLeft,height:s.clientHeight,width:s.clientWidth,
              rowTop,rowBottom:rowTop+parseFloat(style.lineHeight),x,eof,
              selected:s.value.slice(s.selectionStart,s.selectionEnd),
              visible:rowTop>=s.scrollTop-1 && rowTop+parseFloat(style.lineHeight)<=s.scrollTop+s.clientHeight+1
                      && x>=s.scrollLeft-1 && x<=s.scrollLeft+s.clientWidth+1};
    }'''
    try:
        with sync_playwright() as p:
            env = dict(os.environ)
            if 'AXIOM_BROWSER_LIBRARY_PATH' in env:
                env['LD_LIBRARY_PATH'] = env['AXIOM_BROWSER_LIBRARY_PATH']
            browser = p.chromium.launch(executable_path=chromium, headless=True, env=env)
            version = browser.version
            page = browser.new_page(viewport={'width':1280,'height':850})
            page.on('pageerror', lambda err: errors.append(str(err)))
            page.on('request', lambda req: requests.append(req.url))
            page.goto(url)
            expect(page.locator('#inspect')).to_be_enabled()
            source = page.locator('#source')
            for viewport in ((1280,850),(390,844)):
                page.set_viewport_size(dict(width=viewport[0],height=viewport[1]))
                for name, program, order, tokens in cases():
                    source.fill(program)
                    source.evaluate('(s)=>{s.setSelectionRange(0,0);s.scrollTop=0;s.scrollLeft=0}')
                    page.locator('#inspect').click()
                    expect(page.locator('#inspect')).to_be_enabled(timeout=20000)
                    expect(page.locator('#status')).to_have_text('Inspection failed')
                    expect(page.locator('.diagnostic')).to_have_count(len(order))
                    for index, token in zip(order,tokens,strict=True):
                        button = page.locator('.diagnostic').nth(index)
                        button.click()
                        result = source.evaluate(measure)
                        assert result['selected']==token, result
                        observations.append(dict(case=name, viewport=viewport[0], label=button.inner_text(), **result))
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(5)
    digest = lambda path: hashlib.sha256(path.read_bytes()).hexdigest()
    files = sorted(set(source_paths()) | {'tests/playground_scroll_browser.py'})
    return dict(browser=version, compiler_sha256=digest(compiler),
                source_hashes={name:digest(ROOT/name) for name in files},
                observations=observations, external_requests=sum(not r.startswith(url+'/') for r in requests),
                page_errors=errors)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler',type=Path)
    parser.add_argument('output',type=Path)
    parser.add_argument('--chromium')
    args=parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    record=run(args.compiler.resolve(),args.chromium)
    args.output.write_text(json.dumps(record,indent=2)+'\n')
    print('Browser:',record['browser'])
    for row in record['observations']:
        print(row['case'], row['viewport'], row['label'], 'PASS' if row['visible'] else 'FAIL', 'scroll',row['top'],row['left'])
    if record['page_errors'] or record['external_requests'] or not all(x['visible'] for x in record['observations']):
        sys.exit('FAIL diagnostic target not visible')
    print('PASS all source targets visible')
