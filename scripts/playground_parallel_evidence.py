"""Validate same-binary browser observations of pass-selected parallel inspection."""
from datetime import datetime
from pathlib import Path
import hashlib
import re

ROOT=Path(__file__).resolve().parents[1]
CHANGED={'playground/app.js','playground/server.py','tests/playground.py'}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def require(ok, message):
    if not ok:
        raise ValueError('parallel viewer evidence: '+message)

def hexhash(value):
    return isinstance(value,str) and re.fullmatch('[0-9a-f]{64}',value) is not None

def validate(before, after, root=ROOT, check_current=False):
    root=Path(root)
    for r, fixed in ((before,False),(after,True)):
        require(r['schema']==1 and datetime.fromisoformat(r['utc']).utcoffset() is not None
                and r['pass_selector_enabled'] is fixed and r['narrow_check'] is fixed
                and r['loopback_only'] is True and r['browser_errors']==[], 'browser/control state')
        require(hexhash(r['compiler_sha256']) and hexhash(r['chromium_sha256'])
                and isinstance(r['chromium_version'],str) and bool(r['chromium_version'])
                and all(hexhash(h) for h in r['source_hashes'].values()), 'fingerprints')
    for key in ('compiler_sha256','chromium_sha256','chromium_version'):
        require(before[key]==after[key],'same binary/browser')
    a,b=before['source_hashes'],after['source_hashes']
    require(a.keys()==b.keys() and {p for p in a if a[p]!=b[p]}==CHANGED,
            'source fingerprint delta')
    fixture=root/'examples/inspection/parallel_bound.ax'
    source=fixture.read_text()
    require(b[fixture.relative_to(root).as_posix()]==sha(fixture.read_bytes())
            and b['tests/playground_parallel_browser.py']==sha((root/'tests/playground_parallel_browser.py').read_bytes()),
            'fixture and recorder')
    if check_current:
        require(all(sha((root/p).read_bytes())==v for p,v in b.items()),'current source')
    raw='parallel analysis (inspection only; no code generation)\n'
    chosen='parallel analysis (inspection only; no code generation; graph passes: cprop,dse)\n'
    bounds='serial: unproved fixed-shape bounds or same-index access'
    alias='serial: array ownership or read/write independence unproved'
    candidate='candidate, 17 elements; 0 read arrays, 1 write arrays'
    expected=[]
    for name,text,passes,header,proof in (
        ('raw',source,'none',raw,bounds),
        ('proved',source,'both',chosen,candidate),
        ('alias',source.replace('a[i] = i as f64','a[i] = a[i]'),'both',chosen,alias),
        ('trap',source.replace('upper = 17','upper = 18'),'both',chosen,bounds)):
        expected.append(dict(case=name,source_sha256=sha(text.encode()),passes=passes,
                             output=header+'fn main @4:7 bb1: '+proof+'\n'))
    require(before['observations']==expected[:1] and after['observations']==expected,'exact proof observations')
    return len(before['observations']),len(after['observations'])


def validate_clean(record, after, clean):
    """Tie actual browser observations to the same fresh test-disabled binary."""
    require(record['schema']==1 and record['pass_selector_enabled'] is True
            and record['narrow_check'] is True and record['loopback_only'] is True
            and record['browser_errors']==[] and datetime.fromisoformat(record['utc']).utcoffset() is not None,
            'clean browser workflow')
    require(record['compiler_sha256']==clean['compiler_sha256'] and clean['build_testing_off'] is True,
            'clean browser compiler')
    require(all(record[k]==after[k] for k in ('chromium_sha256','chromium_version','source_hashes','observations')),
            'clean browser exact observations')
