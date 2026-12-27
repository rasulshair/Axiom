"""Replay a real inventory in two scan orders without requiring tokei in CI."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def generate(work, data):
    (work / 'scan.json').write_text(json.dumps(data))
    env = dict(os.environ, PATH=f"{work}:{os.environ['PATH']}")
    subprocess.run(['bash', work / 'scripts/loc.sh'], env=env, check=True)
    return (work / 'metrics/loc.json').read_bytes()


with tempfile.TemporaryDirectory() as tmp:
    work = Path(tmp)
    shutil.copytree(ROOT / 'scripts', work / 'scripts')
    scanner = work / 'tokei'
    scanner.write_text('#!/bin/sh\ncat scan.json\n')
    scanner.chmod(0o755)
    data = json.loads((ROOT / 'metrics/loc.json').read_text())
    for language in data.values():
        for group in [language['reports'], *language['children'].values()]:
            group.sort(key=lambda entry: entry['name'], reverse=True)
    reverse = generate(work, data)
    for language in data.values():
        for group in [language['reports'], *language['children'].values()]:
            group.reverse()
    forward = generate(work, dict(reversed(data.items())))
    if reverse != forward:
        raise SystemExit('inventory bytes depend on scan order')
    if json.loads(forward) != data:
        raise SystemExit('inventory changed counts, dropped entries or failed to sort by path')

    # A tool can write valid JSON and still report a failed scan.
    scanner.write_text('#!/bin/sh\ncat scan.json\nexit 1\n')
    try:
        generate(work, {})
    except subprocess.CalledProcessError:
        if (work / 'metrics/loc.json').read_bytes() != forward:
            raise SystemExit('failed scan replaced the last good inventory')
    else:
        raise SystemExit('ignored scanner failure')

print('Inventory order, record preservation and failed scan recovery PASS')

# Keep metadata counting regressions in the same CI group as source inventory.
subprocess.run([sys.executable, ROOT/'tests/defect_evidence_checks.py'], check=True)
