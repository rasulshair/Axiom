"""Exercise malformed HTTP framing/JSON and recovery on the real local server."""
import argparse
import http.client
import json
from pathlib import Path
import re
import select
import socket
import subprocess
import sys
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
SOURCE = 'fn main()->i64 {print(42); return 0;}'
GOOD = dict(source=SOURCE, mode='graph', route='graph', level=0, passes='none')


def cases():
    good = json.dumps(GOOD).encode()
    # HTTP headers use Latin-1; superscript two isdigit() but int() rejects it.
    yield 'non-ascii-length', [b'Content-Length: \xb2'], b'', 400
    yield 'missing-length', [], b'', 400
    yield 'duplicate-length', [b'Content-Length: 0']*2, b'', 400
    yield 'transfer-encoding', [b'Content-Length: 0',b'Transfer-Encoding: chunked'], b'', 400
    yield 'over-limit-length', [b'Content-Length: 999999999'], b'', 413
    yield 'signed-length', [b'Content-Length: +0'], b'', 400
    yield 'truncated-body', [b'Content-Length: 5'], b'{}', 400
    for name, body, status in (
        ('malformed-json', b'{', 400),
        ('invalid-encoding', b'\xff', 400),
        ('huge-integer', good.replace(b'"level": 0', b'"level": '+b'9'*5000), 400),
        ('oversized-source', json.dumps(dict(GOOD,source='x'*65537)).encode(), 400),
        ('boolean-level', json.dumps(dict(GOOD,level=True)).encode(), 400),
        ('valid-inspection',good,200),
    ):
        yield name,[f'Content-Length: {len(body)}'.encode()],body,status


def observe(compiler):
    proc = subprocess.Popen([sys.executable,'-m','playground.server','--compiler',str(compiler.resolve()),'--port','0'],
                            cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
    rows=[]
    try:
        if not select.select([proc.stdout],[],[],10)[0]:
            raise TimeoutError("local viewer did not start")
        url=proc.stdout.readline().strip().split()[-1]
        assert re.fullmatch(r'http://127\.0\.0\.1:\d+',url)
        port=int(url.rsplit(':',1)[1])
        with urlopen(url,timeout=10) as response:
            token=re.search(r'<meta name="axiom-session" content="([^"]+)"',response.read().decode())[1]
        base=f'POST /api/inspect HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\nOrigin: {url}\r\nX-Axiom-Token: {token}\r\nContent-Type: application/json\r\nConnection: close\r\n'.encode()
        for name, headers, body, want in cases():
            with socket.create_connection(('127.0.0.1',port),timeout=10) as conn:
                conn.sendall(base+b'\r\n'.join(headers)+ (b'\r\n' if headers else b'') +b'\r\n'+body)
                conn.shutdown(socket.SHUT_WR)
                response=http.client.HTTPResponse(conn)
                try:
                    response.begin()
                    status=response.status
                    payload=json.loads(response.read())
                    valid_content=response.getheader('Content-Type','').startswith('application/json')
                    if status==200:
                        valid=(valid_content and payload.get('ok') is True and not payload.get('error')
                               and 'fn main' in payload.get('output','')
                               and [f['name'] for f in payload.get('functions',[])]==['main'])
                    else:
                        valid=valid_content and isinstance(payload.get('error'),str) and bool(payload['error'])
                except http.client.RemoteDisconnected:
                    status=None;valid=False
                finally:
                    response.close()
            rows.append(dict(case=name,status=status,expected_status=want,json_response=valid))
    finally:
        proc.terminate()
        _,err=proc.communicate(timeout=10)
    # The request's random local session token and port are intentionally not logged.
    return dict(kind='playground-http-boundaries',rows=rows,traceback='Traceback (most recent call last)' in err,stderr_bytes=len(err.encode()))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler',type=Path)
    parser.add_argument('--observe',action='store_true',help='record actual outcomes even on regression')
    args=parser.parse_args()
    observed=observe(args.compiler)
    print(json.dumps(observed,sort_keys=True))
    if not args.observe:
        assert all(row['status']==row['expected_status'] and row['json_response'] for row in observed['rows']),observed
        assert observed['stderr_bytes']==0 and not observed['traceback'],observed
