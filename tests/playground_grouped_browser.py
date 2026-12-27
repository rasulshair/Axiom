"""Verify a long edited expression's diagnostic navigation in real Chromium."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import threading

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from playground.server import Inspector, make_server
from playground_clean import source_paths
from right_expressions import grouped


def cases():
    expr = grouped('7')
    prefix = 'fn main()->i64 {\n  let x='
    valid = prefix + expr + ';\n  print(x);\n  return 0;\n}\n'
    malformed = {
        'missing-operand': (prefix + expr + '+;\n  let = 0;\n  return 0;\n}\n',
                            [('expected expression', ';'), ('expected binding name', '=')]),
        'missing-close': (prefix + '(' + expr + ';\n  let = 0;\n  return 0;\n}\n',
                          [("expected ')'", ';'), ('expected binding name', '=')]),
        'wrong-type': (prefix + expr + '+true;\n  return 0;\n}\n',
                       [('expected i64, got bool', 't')]),
    }
    for name, (source, hints) in malformed.items():
        diagnostics = []
        for line, (message, token) in enumerate(hints, 2):
            column = source.splitlines()[line-1].rindex(token) + 1
            if token == 't':
                column = source.splitlines()[line-1].index('true') + 1
            diagnostics.append(dict(line=line, column=column, token=token,
                                    label=f'{line}:{column} · error: {message}'))
        yield name, source, diagnostics, valid


def sha(data):
    return hashlib.sha256(data).hexdigest()


def test(compiler, executable):
    # Browser is an optional test dependency, never needed for report replay.
    from playwright.sync_api import sync_playwright, expect
    samples = {name: (ROOT/'examples'/f'{name}.ax').read_text()
               for name in ('mean', 'parallel', 'fit', 'matvec')}
    adapter = Inspector(compiler, samples)
    server = make_server(adapter, 0)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    url = f'http://127.0.0.1:{server.server_port}'
    observations, errors, requests = [], [], []
    try:
        with sync_playwright() as p:
            env = dict(os.environ)
            if 'AXIOM_BROWSER_LIBRARY_PATH' in env:
                env['LD_LIBRARY_PATH'] = env['AXIOM_BROWSER_LIBRARY_PATH']
            browser = p.chromium.launch(executable_path=executable, headless=True, env=env)
            version = browser.version
            page = browser.new_page(viewport={'width': 1280, 'height': 850})
            page.on('pageerror', lambda err: errors.append(str(err)))
            page.on('request', lambda req: requests.append(req.url))
            page.goto(url)
            expect(page.locator('#source')).to_have_value(samples['mean'])
            page.locator('#mode').select_option('llvm')
            page.locator('#route').select_option('graph')
            page.locator('#level').select_option('3')
            page.locator('#passes').select_option('both')

            def inspect(source):
                page.locator('#source').fill(source)
                expect(page.locator('#raw')).not_to_be_visible()
                page.locator('#inspect').click()
                expect(page.locator('#inspect')).to_be_enabled(timeout=20000)

            def repaired(name, source):
                inspect(source)
                expect(page.locator('#status')).to_have_text('Verified compiler output')
                expect(page.locator('#diagnostics')).not_to_be_visible()
                actual = page.locator('#raw').text_content()
                baseline = adapter.inspect(dict(source=source, mode='llvm', route='graph',
                                                level=3, passes='both'))
                assert baseline['ok'] and not baseline['error'] and actual == baseline['output']
                assert '@ax_print_i64(i64 4207)' in actual
                observations.append(dict(case=name, source_sha256=sha(source.encode()), ok=True,
                                         output=actual))

            entries = list(cases())
            repaired('initial', entries[0][3])
            for name, source, expected, valid in entries:
                inspect(source)
                expect(page.locator('#status')).to_have_text('Inspection failed')
                expect(page.locator('#raw')).not_to_be_visible()
                expect(page.locator('.diagnostic')).to_have_count(len(expected))
                selected = []
                for index, item in enumerate(expected):
                    button = page.locator('.diagnostic').nth(index)
                    expect(button).to_have_text(item['label'])
                    label = button.inner_text()
                    button.click()
                    line, column = item['line'], item['column']
                    expect(page.locator('#position')).to_have_text(f'Line {line}, column {column}')
                    token = page.locator('#source').evaluate(
                        '(s)=>s.value.slice(s.selectionStart,s.selectionEnd)')
                    assert token == item['token']
                    selected.append(dict(label=label, line=line, column=column, token=token))
                observations.append(dict(case=name, source_sha256=sha(source.encode()), ok=False,
                                         diagnostics=selected))
                repaired(name+'-repaired', valid)
            assert not errors and all(req.startswith(url+'/') for req in requests)
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(5)
    files = sorted(set(source_paths()) | {'tests/right_expressions.py',
                                         'tests/playground_grouped_browser.py'})
    return dict(browser=version, compiler_revision=subprocess.check_output(
                    ['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
                compiler_sha256=sha(compiler.read_bytes()),
                source_hashes={file: sha((ROOT/file).read_bytes()) for file in files},
                observations=observations, external_requests=sum(not r.startswith(url+'/') for r in requests),
                page_errors=errors)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--chromium')
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    result = test(args.compiler.resolve(), args.chromium)
    args.output.write_text(json.dumps(result, indent=2)+'\n')
    print('Browser:', result['browser'])
    print('PASS exact grouped-expression diagnostic clicks, repaired LLVM output and local-only requests')
