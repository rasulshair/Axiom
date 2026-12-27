"""Check editor navigation for byte diagnostics and EOF using real Chromium."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import threading

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from playground.server import Inspector, make_server
from playground_clean import source_paths


def cases():
    for name, text, messages in (
        ('missing-brace', 'fn main()->i64 {\n  return 0;', ["expected '}'"]),
        ('trailing-newline', 'fn main()->i64 {\n  return 0;\n', ["expected '}'"]),
        ('missing-paren', 'fn main()->i64 {\n  return (0', ["expected ')'", "expected '}'"]),
        ('comment-eof', 'fn main()->i64 {\n\treturn 0; // café', ["expected '}'"]),
    ):
        rows = text.split('\n')
        line, col = len(rows), len(rows[-1].encode()) + 1
        yield name, text, '', [(line, col, msg) for msg in messages], f'Line {line}, column {col}'
    for name, character in (('latin', 'é'), ('astral', '🙂')):
        prefix = 'fn main()->i64 {\n\tlet x = '
        text = prefix + character + ';\n  return 0;\n}\n'
        column = len(prefix.split('\n')[-1].encode()) + 1
        end = column + len(character.encode()) - 1
        yield name, text, character, [(2, c, 'unexpected character') for c in range(column, end+1)], f'Line 2, byte columns {column}–{end}'


VALID = 'fn main()->i64 {\n  print(17);\n  return 0;\n}\n'


def sha(data):
    return hashlib.sha256(data).hexdigest()


def run(compiler, executable):
    from playwright.sync_api import sync_playwright, expect
    adapter = Inspector(compiler, {name: (ROOT/'examples'/f'{name}.ax').read_text()
                                  for name in ('mean', 'parallel', 'fit', 'matvec')})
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
            expect(page.locator('#inspect')).to_be_enabled()
            page.locator('#mode').select_option('llvm')
            page.locator('#route').select_option('graph')
            page.locator('#level').select_option('3')
            page.locator('#passes').select_option('both')

            def inspect(source):
                page.locator('#source').fill(source)
                expect(page.locator('#raw')).not_to_be_visible()
                page.locator('#inspect').click()
                expect(page.locator('#inspect')).to_be_enabled(timeout=20000)

            for name, source, token, locations, position in cases():
                inspect(source)
                expect(page.locator('#status')).to_have_text('Inspection failed')
                expect(page.locator('#raw')).not_to_be_visible()
                expect(page.locator('.diagnostic')).to_have_count(len(locations))
                clicks = []
                for i, (line, col, msg) in enumerate(locations):
                    button = page.locator('.diagnostic').nth(i)
                    expect(button).to_have_text(f'{line}:{col} · error: {msg}')
                    button.click()
                    selection = page.locator('#source').evaluate(
                        '(s)=>({start:s.selectionStart,end:s.selectionEnd,token:s.value.slice(s.selectionStart,s.selectionEnd),atEnd:s.selectionEnd===s.value.length})')
                    assert selection['token'] == token
                    if not token:
                        assert selection['start'] == selection['end'] and selection['atEnd']
                    clicks.append(dict(label=button.inner_text(), selection=selection,
                                       position=page.locator('#position').inner_text()))
                observations.append(dict(case=name, source=source, clicks=clicks))
            inspect(VALID)
            expect(page.locator('#status')).to_have_text('Verified compiler output')
            expect(page.locator('#diagnostics')).not_to_be_visible()
            actual = page.locator('#raw').text_content()
            result = adapter.inspect(dict(source=VALID, mode='llvm', route='graph', level=3, passes='both'))
            assert result['ok'] and not result['error'] and actual == result['output']
            assert '@ax_print_i64(i64 17)' in actual
            browser.close()
    finally:
        server.shutdown()
        server.server_close()
        thread.join(5)
    files = sorted(set(source_paths()) | {'tests/playground_coordinates_browser.py'})
    return dict(browser=version, compiler_revision=subprocess.check_output(
                    ['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
                compiler_sha256=sha(compiler.read_bytes()),
                source_hashes={f: sha((ROOT/f).read_bytes()) for f in files},
                observations=observations, repaired_source=VALID, repaired_output=actual,
                external_requests=sum(not r.startswith(url+'/') for r in requests), page_errors=errors)


def failures(record):
    return [f"{row['case']} {click['label']}: {click['position']!r} instead of {expected!r}"
            for row, (_, _, _, _, expected) in zip(record['observations'], cases(), strict=True)
            for click in row['clicks'] if click['position'] != expected]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--chromium')
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    record = run(args.compiler.resolve(), args.chromium)
    args.output.write_text(json.dumps(record, indent=2)+'\n')
    errors = failures(record)
    print('Browser:', record['browser'])
    if record['external_requests'] or record['page_errors'] or errors:
        print('\n'.join(errors))
        sys.exit('FAIL editor source coordinate presentation')
    print('PASS exact EOF navigation, selected UTF-8 byte ranges, repaired LLVM and local-only requests')
