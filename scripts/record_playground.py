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
SOURCES_V2 = (*SOURCES, 'tests/playground_unroll_browser.py', 'bench/boundary_bench.py')
SOURCES_V3 = (*SOURCES_V2, 'tests/playground_slp_browser.py', 'examples/matvec.ax')
SOURCES_V4 = (*SOURCES_V3, 'tests/playground_remarks_browser.py')
PASS_LINES = (
    'PASS real graph edges, drawn canvas, instruction-to-source navigation',
    'PASS editable source, before/after Axiom passes, direct and graph LLVM, assembly',
    'PASS diagnostic source mapping and recovery after malformed input',
    'PASS 390 px responsive layout; no page errors or external requests',
)
UNROLL_LINES = (
    'PASS exact default, late LLVM and disabled-ordinary assembly; stale output cleared',
    'PASS incompatible controls reset to default, valid source check',
    'PASS 390 px layout; no page errors or external requests',
)


SLP_LINES = (
    'PASS matrix-vector example load, edited source check and reset',
    'PASS exact default and SLP LLVM, combined late-unroll assembly, stale output clearing',
    'PASS incompatible route, level and view reset SLP without breaking ordinary inspection',
    'PASS 390 px SLP controls; no page errors or external requests',
)


REMARK_LINES = (
    'PASS separate located remarks, exact LLVM, kernel and initialization source navigation, non-navigable SLP remark',
    'PASS exact assembly for both routes, option resets, empty remarks and stale result clearing',
    'PASS 390 px located remarks; no page errors or external requests',
)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def validate_browser_output(raw, schema=1):
    lines = raw.decode('utf-8').splitlines()
    first = 1 + len(PASS_LINES)
    if not lines or not re.fullmatch(r'Browser: \d+\.\d+\.\d+\.\d+', lines[0]) or tuple(lines[1:first]) != PASS_LINES:
        raise ValueError('incomplete or unexpected browser workflow output')
    if schema == 1 and len(lines) != first:
        raise ValueError('unexpected historical browser workflow output')
    second = first + 1 + len(UNROLL_LINES)
    if schema in (2,3,4) and (len(lines) < second or lines[first] != lines[0] or
                            tuple(lines[first+1:second]) != UNROLL_LINES or
                            schema == 2 and len(lines) != second):
        raise ValueError('incomplete unroll browser workflow output')
    third = second + 1 + len(SLP_LINES)
    if schema in (3,4) and (len(lines) < third or lines[second] != lines[0] or
                            tuple(lines[second+1:third]) != SLP_LINES or
                            schema == 3 and len(lines) != third):
        raise ValueError('incomplete SLP browser workflow output')
    if schema == 4 and (len(lines) <= third or lines[third] != lines[0] or
                        tuple(lines[third+1:]) != REMARK_LINES):
        raise ValueError('incomplete remarks browser workflow output')
    return lines[0].removeprefix('Browser: ')


def validate_playground(record, raw):
    schema = record.get('schema')
    if (type(schema) is not int or schema not in (1, 2, 3, 4) or type(record.get('returncode')) is not int or
        record['returncode'] != 0 or record.get('browser') != validate_browser_output(raw, schema) or
        record.get('log_sha256') != digest(raw) or not record.get('utc') or
        not re.fullmatch(r'[0-9a-f]{40}',record.get('revision','')) or
        not re.fullmatch(r'[0-9a-f]{64}',record.get('compiler_sha256',''))):
        raise ValueError('wrong local playground browser evidence')
    if schema == 1:
        pin = json.loads((ROOT/'metrics/verification/playground-browser-provenance.json').read_text())
        if (pin['measured_revision'] != '7ce0e9c6b8dc8a7957b2f558b8b6c4eb14092519' or
            pin['recorded_parent'] != 'ac57c965a4b407dfbcff06399201c1ade8acf6e1' or
            record['revision'] != pin['recorded_parent'] or set(pin['source_hashes']) != set(SOURCES) or
            record.get('source_hashes') != pin['source_hashes']):
            raise ValueError('wrong local playground browser evidence')
    elif schema == 2:
        pin=json.loads((ROOT/'metrics/verification/playground-unroll-browser-provenance.json').read_text())
        if (pin['measured_revision'] != '5dd90b762b2160b586ea7aca86d1e3525f13941f' or
            pin['recorded_parent'] != '922ebc8d6004b8b00f0a2a37c30db40af659f0e1' or
            record['revision'] != pin['recorded_parent'] or set(pin['source_hashes']) != set(SOURCES_V2) or
            record.get('source_hashes') != pin['source_hashes']):
            raise ValueError('wrong local playground browser evidence')
    elif schema == 3:
        pin=json.loads((ROOT/'metrics/verification/playground-slp-browser-provenance.json').read_text())
        if (pin['measured_revision'] != '95829d35e6a04d5a86d0a518e5c6a0351eabaf61' or
            pin['recorded_parent'] != '62eb9efd89d515d5c6e3b80cbe7733da242ff1c9' or
            record['revision'] != pin['recorded_parent'] or set(pin['source_hashes']) != set(SOURCES_V3) or
            record.get('source_hashes') != pin['source_hashes']):
            raise ValueError('wrong local playground browser evidence')
    elif record['revision'] == '11ff773845a68b4df16438fb8f9af353b7c96f3c':
        # The checked-in browser run used the sources committed together in
        # 7ddbe15. Do not label today's server changes as browser-tested.
        pin=json.loads((ROOT/'metrics/verification/playground-remarks-browser-provenance.json').read_text())
        if (pin['measured_revision'] != '7ddbe154958caa8bbbede521acbc4854b6dca9f5' or
            pin['recorded_parent'] != '11ff773845a68b4df16438fb8f9af353b7c96f3c' or
            record['revision'] != pin['recorded_parent'] or set(pin['source_hashes']) != set(SOURCES_V4) or
            record.get('source_hashes') != pin['source_hashes']):
            raise ValueError('wrong local playground browser evidence')
    elif record.get('source_hashes') != {p:digest((ROOT/p).read_bytes()) for p in SOURCES_V4}:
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
    args = [sys.executable, str(ROOT/'tests/playground_unroll_browser.py'), str(compiler)]
    if chromium:
        args.extend(['--chromium', chromium])
    other = subprocess.run(args, capture_output=True, timeout=120, cwd=ROOT)
    if other.returncode or other.stderr:
        sys.stdout.buffer.write(other.stdout)
        sys.stderr.buffer.write(other.stderr)
        raise RuntimeError('unroll browser workflow failed; no successful evidence saved')
    args = [sys.executable, str(ROOT/'tests/playground_slp_browser.py'), str(compiler)]
    if chromium:
        args.extend(['--chromium', chromium])
    if screenshots:
        args.extend(['--screenshots', str(screenshots.resolve())])
    slp = subprocess.run(args,capture_output=True,timeout=120,cwd=ROOT)
    if slp.returncode or slp.stderr:
        sys.stdout.buffer.write(slp.stdout)
        sys.stderr.buffer.write(slp.stderr)
        raise RuntimeError('SLP browser workflow failed; no successful evidence saved')
    args = [sys.executable, str(ROOT/'tests/playground_remarks_browser.py'), str(compiler)]
    if chromium:
        args.extend(['--chromium', chromium])
    remarks=subprocess.run(args,capture_output=True,timeout=120,cwd=ROOT)
    if remarks.returncode or remarks.stderr:
        sys.stdout.buffer.write(remarks.stdout)
        sys.stderr.buffer.write(remarks.stderr)
        raise RuntimeError('remarks browser workflow failed; no successful evidence saved')
    raw = proc.stdout + other.stdout + slp.stdout + remarks.stdout
    browser = validate_browser_output(raw, 4)
    info = dict(schema=4,utc=datetime.now(timezone.utc).isoformat(),
                revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
                compiler_sha256=digest(compiler.read_bytes()),browser=browser,returncode=proc.returncode,
                log_sha256=digest(raw),source_hashes={p:digest((ROOT/p).read_bytes()) for p in SOURCES_V4})
    validate_playground(info,raw)
    log.write_bytes(raw)
    output.write_text(json.dumps(info,indent=2)+'\n')
    sys.stdout.buffer.write(raw)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('compiler',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--chromium');p.add_argument('--screenshots',type=Path)
    args=p.parse_args()
    record(args.compiler,args.output,args.chromium,args.screenshots)
