#!/usr/bin/env python3
"""Run the optional real browser workflow and archive successful raw evidence."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ('playground/__init__.py','playground/server.py','playground/index.html',
           'playground/style.css','playground/app.js','tests/playground_browser.py',
           'tests/playground.py','scripts/record_playground.py',
           'examples/mean.ax','examples/parallel.ax','examples/fit.ax')
PASS_LINES = (
    'PASS real graph edges, drawn canvas, instruction-to-source navigation',
    'PASS editable source, before/after Axiom passes, direct and graph LLVM, assembly',
    'PASS diagnostic source mapping and recovery after malformed input',
    'PASS 390 px responsive layout; no page errors or external requests',
)

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def validate_browser_output(raw):
    lines = raw.decode('utf-8').splitlines()
    if not lines or not re.fullmatch(r'Browser: \d+\.\d+\.\d+\.\d+',lines[0]) or tuple(lines[1:]) != PASS_LINES:
        raise ValueError('incomplete or unexpected browser workflow output')
    return lines[0].removeprefix('Browser: ')

def validate_playground(record, raw):
    if (record.get('schema') != 1 or type(record.get('returncode')) is not int or
        record['returncode'] != 0 or record.get('browser') != validate_browser_output(raw) or
        record.get('log_sha256') != digest(raw) or not record.get('utc') or
        not re.fullmatch(r'[0-9a-f]{40}',record.get('revision','')) or
        not re.fullmatch(r'[0-9a-f]{64}',record.get('compiler_sha256','')) or
        record.get('source_hashes') != {p:digest((ROOT/p).read_bytes()) for p in SOURCES}):
        raise ValueError('wrong local playground browser evidence')

def record(compiler, output, chromium, screenshots):
    compiler = compiler.resolve()
    log = output.with_suffix('.log')
    if output.exists() or log.exists():
        raise FileExistsError('choose new record and log paths')
    args = [sys.executable, str(ROOT/'tests/playground_browser.py'), str(compiler)]
    if chromium:
        args.extend(['--chromium', chromium])
    if screenshots:
        args.extend(['--screenshots',str(screenshots.resolve())])
    proc = subprocess.run(args,capture_output=True,timeout=120,cwd=ROOT)
    if proc.returncode or proc.stderr:
        sys.stdout.buffer.write(proc.stdout)
        sys.stderr.buffer.write(proc.stderr)
        raise RuntimeError('browser workflow failed; no successful evidence saved')
    browser = validate_browser_output(proc.stdout)
    info = dict(schema=1,utc=datetime.now(timezone.utc).isoformat(),
                revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
                compiler_sha256=digest(compiler.read_bytes()),browser=browser,returncode=proc.returncode,
                log_sha256=digest(proc.stdout),source_hashes={p:digest((ROOT/p).read_bytes()) for p in SOURCES})
    validate_playground(info,proc.stdout)
    log.write_bytes(proc.stdout)
    output.write_text(json.dumps(info,indent=2)+'\n')
    sys.stdout.buffer.write(proc.stdout)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('compiler',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--chromium');p.add_argument('--screenshots',type=Path)
    args=p.parse_args()
    record(args.compiler,args.output,args.chromium,args.screenshots)
