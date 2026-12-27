"""Check measured local HTTP failures and recovery against live release tests."""
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
CASES = (('non-ascii-length', 400), ('missing-length', 400), ('duplicate-length', 400),
         ('transfer-encoding', 400), ('over-limit-length', 413), ('signed-length', 400),
         ('truncated-body', 400), ('malformed-json', 400), ('invalid-encoding', 400),
         ('huge-integer', 400), ('oversized-source', 400), ('boolean-level', 400),
         ('valid-inspection', 200))
FAILURES = {'non-ascii-length', 'huge-integer'}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def need(ok, reason):
    if not ok:
        raise ValueError('playground HTTP evidence: ' + reason)


def expected(red=False):
    return [dict(case=name, expected_status=status,
                 status=None if red and name in FAILURES else status,
                 json_response=not (red and name in FAILURES))
            for name, status in CASES]


def validate(record, detail, root=ROOT):
    need(record.get('schema') == 1 and
         record.get('baseline_revision') == '6b66823e662e3121cee5b68529fbef9c97291a51' and
         re.fullmatch(r'3\.\d+\.\d+', record.get('python', '')) and
         record.get('test_sha256') == sha((root/'tests/playground_http_bounds.py').read_bytes()) and
         # The historical red/green measurement belongs to the original fixed
         # server, not to every later viewer revision. The live release detail
         # below independently requires all thirteen cases on the current one.
         record.get('server_sha256') == '0bbbe237a3d39e0fc35c4432fc714ec15e594d68b2dd0e0c1bf91ebe1e410b95' and
         record.get('compiler_sha256') == 'd2130f63b0c3d93aacb47da2b76808779d3a4281edb09fb4aa1a2dc4fe6cf900' and
         record.get('baseline_server_sha256') == '9f1bef21ccd77cfef4bf9466a734c5baa7c7c078a6efeced65c4faa10ecb00a9' and
         record['baseline_server_sha256'] != record['server_sha256'], 'provenance')
    red, green = record['red'], record['green']
    need(red.get('kind') == 'playground-http-boundaries' and red.get('rows') == expected(True) and
         red.get('traceback') is True and type(red.get('stderr_bytes')) is int and red['stderr_bytes'] > 0,
         'baseline failure/control record')
    want = dict(kind='playground-http-boundaries', rows=expected(), traceback=False, stderr_bytes=0)
    need(green == want, 'candidate responses or server error output')
    live = [json.loads(line) for line in detail.splitlines()
            if line.startswith('{"kind": "playground-http-boundaries"')]
    need(live == [want], 'missing or inconsistent live release HTTP check')
    return len(FAILURES), len(CASES)
