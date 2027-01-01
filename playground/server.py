#!/usr/bin/env python3
"""Local-only, bounded Axiom inspection server. No native execution endpoint."""
import argparse
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import re
import secrets
import selectors
import signal
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
ASSETS = Path(__file__).resolve().parent
MAX_SOURCE = 64 * 1024
MAX_REQUEST = 6 * MAX_SOURCE + 1024
MAX_OUTPUT = 2 * 1024 * 1024
TIMEOUT = 15
MODES = {'check': '--check', 'graph': '--dump-ir', 'liveness': '--dump-liveness',
         'parallel': '--dump-parallel', 'llvm': '--emit-llvm', 'asm': '--emit-asm'}
UNROLL = {'default': (), 'none': ('--ir-unroll=none',), 'late': ('--ir-unroll=late',)}
PASSES = {'none': (), 'cprop': ('--ir-cprop',), 'dse': ('--ir-dse',),
          'both': ('--ir-cprop', '--ir-dse')}
ASSET_TYPES = {'/': ('index.html', 'text/html; charset=utf-8'),
               '/app.js': ('app.js', 'text/javascript; charset=utf-8'),
               '/style.css': ('style.css', 'text/css; charset=utf-8')}


class RequestError(ValueError):
    pass


def bounded_integer(text):
    # The only numeric request field is a small optimization level. Avoid
    # version-dependent decoding of arbitrarily long JSON integers.
    if len(text) > 8:
        raise RequestError('integer exceeds inspection limit')
    return int(text)


def parse_graph(text):
    """Parse the verified text dump; reject rather than invent missing edges."""
    functions = []
    current = block = None
    for line in text.splitlines():
        fn = re.fullmatch(r'fn (\w+) -> (.+)', line)
        bb = re.fullmatch(r'(bb\d+):', line)
        if fn:
            current = {'name': fn[1], 'result': fn[2], 'blocks': [], 'edges': []}
            functions.append(current)
            block = None
        elif bb and current is not None:
            block = {'id': bb[1], 'instructions': []}
            current['blocks'].append(block)
        elif current is not None and line.startswith('  '):
            if block is None:
                block = {'id':'bb0', 'instructions':[]}
                current['blocks'].append(block)
            match = re.fullmatch(r'  (.+) @(\d+):(\d+)', line)
            if not match:
                raise ValueError('unrecognized typed instruction')
            block['instructions'].append({'text':match[1], 'line':int(match[2]), 'column':int(match[3])})
        else:
            raise ValueError('unrecognized typed graph')
    if not functions or len({f['name'] for f in functions}) != len(functions):
        raise ValueError('missing or repeated functions')
    for fn in functions:
        ids = [b['id'] for b in fn['blocks']]
        if not ids or ids != [f'bb{i}' for i in range(len(ids))]:
            raise ValueError('missing or repeated blocks')
        for b in fn['blocks']:
            instructions = b['instructions']
            if not instructions:
                raise ValueError('empty basic block')
            terminal = instructions[-1]['text']
            op = terminal.split()[0]
            targets = re.findall(r'\bbb\d+\b', terminal)
            kinds = {'br': ('true','false'), 'jump': ('jump',), 'goto': ('goto',),
                     'back': ('back',), 'ret': ()}.get(op)
            if kinds is None or len(kinds) != len(targets) or any(t not in ids for t in targets):
                raise ValueError('unrecognized or malformed block terminator')
            fn['edges'].extend({'from':b['id'], 'to':target, 'kind':kind}
                               for target,kind in zip(targets,kinds))
    return functions


def bounded_run(args, cwd):
    """Capture at most MAX_OUTPUT bytes total, with a wall deadline."""
    start = time.monotonic()
    with subprocess.Popen(args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                          stdin=subprocess.DEVNULL, start_new_session=True) as proc:
        streams = {proc.stdout: bytearray(), proc.stderr: bytearray()}
        with selectors.DefaultSelector() as mux:
            for stream in streams:
                mux.register(stream, selectors.EVENT_READ)
                os.set_blocking(stream.fileno(), False)
            try:
                total = 0
                while mux.get_map():
                    remaining = TIMEOUT - (time.monotonic() - start)
                    if remaining <= 0:
                        raise TimeoutError('inspection exceeded the local time limit')
                    for selection, _ in mux.select(remaining):
                        stream = selection.fileobj
                        data = os.read(stream.fileno(), 65536)
                        if not data:
                            mux.unregister(stream)
                            continue
                        total += len(data)
                        if total > MAX_OUTPUT:
                            raise ValueError('inspection exceeded the local output limit')
                        streams[stream].extend(data)
                rc = proc.wait(timeout=max(0.001, TIMEOUT-(time.monotonic()-start)))
                return rc, *(data.decode('utf-8',errors='replace') for data in streams.values())
            except (TimeoutError, ValueError, subprocess.TimeoutExpired):
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.wait()
                raise


def separate_remarks(stderr, source):
    """Extract only recognized optimization remarks; retain other stderr verbatim."""
    remarks, other = [], []
    source_lines = source.split('\n')
    for raw in stderr.splitlines(keepends=True):
        line = raw.rstrip('\r\n')
        if not line.startswith(('loop-vectorize ', 'slp-vectorizer ')):
            other.append(raw)
            continue
        anchor = re.search(r' \[source playground\.ax:(\d+):(\d+)\]$', line)
        position = (None, None)
        if anchor:
            row, col = int(anchor[1]), int(anchor[2])
            if 1 <= row <= len(source_lines):
                encoded = source_lines[row-1].encode('utf-8')
                if 1 <= col <= len(encoded) and encoded[col-1] & 0xC0 != 0x80:
                    position = (row, col)
        # Preserve the exact diagnostic, even when its location is unavailable.
        remarks.append({'text':line, 'line':position[0], 'column':position[1]})
    return remarks, ''.join(other)


class Inspector:
    def __init__(self, compiler, examples):
        self.compiler = Path(compiler).resolve()
        self.examples = examples
        if not self.compiler.is_file() or not os.access(self.compiler, os.X_OK):
            raise ValueError('compiler not executable; run ./axiom check examples/mean.ax first')

    def inspect(self, payload):
        required = {'source','mode','passes','route','level'}
        if not isinstance(payload, dict) or not required <= set(payload) <= required | {'unroll', 'slp', 'remarks'}:
            raise RequestError('invalid inspection request')
        source,mode,passes,route,level = (payload[k] for k in ('source','mode','passes','route','level'))
        unroll = payload.get('unroll', 'default')
        slp = payload.get('slp', False)
        remarks = payload.get('remarks', False)
        if not isinstance(source,str) or '\x00' in source:
            raise RequestError('source must be text without NUL bytes')
        try:
            size = len(source.encode('utf-8'))
        except UnicodeEncodeError as e:
            raise RequestError('source must be valid UTF-8') from e
        if size > MAX_SOURCE:
            raise RequestError('source exceeds the 64 KiB limit')
        if not isinstance(mode,str) or mode not in MODES or not isinstance(passes,str) or passes not in PASSES:
            raise RequestError('unsupported inspection operation or pass')
        if route not in ('direct','graph') or type(level) is not int or not 0 <= level <= 3:
            raise RequestError('unknown compiler route or level')
        if passes != 'none' and mode not in ('graph','parallel') and (mode not in ('llvm','asm') or route != 'graph'):
            raise RequestError('selected scalar passes require the typed graph')
        if not isinstance(unroll, str) or unroll not in UNROLL:
            raise RequestError('unsupported LLVM loop schedule')
        if unroll != 'default' and (mode not in ('llvm','asm') or route != 'graph' or level == 0):
            raise RequestError('loop schedule requires optimized graph LLVM IR or assembly')
        if type(slp) is not bool:
            raise RequestError('SLP selection must be a boolean')
        if slp and (mode not in ('llvm','asm') or route != 'graph' or level < 2):
            raise RequestError('SLP requires O2/O3 graph LLVM IR or assembly')
        if type(remarks) is not bool:
            raise RequestError('remarks selection must be a boolean')
        if remarks and (mode not in ('llvm','asm') or level == 0):
            raise RequestError('remarks require optimized LLVM IR or assembly')
        with tempfile.TemporaryDirectory(prefix='axiom-playground-') as folder:
            path = Path(folder)/'playground.ax'
            path.write_text(source, encoding='utf-8')
            args = [str(self.compiler), str(path), MODES[mode]]
            if mode in ('llvm','asm'):
                args.append(f'-O{level}')
                if route == 'graph':
                    args.append('--via-ir')
            args.extend(PASSES[passes])
            args.extend(UNROLL[unroll])
            if slp:
                args.append('--ir-slp')
            if remarks:
                args.append('--remarks')
            try:
                rc, output, error = bounded_run(args, folder)
            except (OSError, TimeoutError, ValueError, subprocess.TimeoutExpired) as exc:
                if isinstance(exc, (TimeoutError, subprocess.TimeoutExpired)):
                    reason = 'inspection exceeded the local time limit'
                elif isinstance(exc, ValueError):
                    reason = 'inspection exceeded the local output limit'
                else:
                    reason = 'could not start the local compiler'
                return {'ok':False,'output':'','error':f'Inspection stopped: {reason}',
                        'diagnostics':[],'functions':[],'remarks':[]}
            output, error = (text.replace(str(path),'playground.ax') for text in (output,error))
        located, error = separate_remarks(error, source) if rc == 0 and remarks else ([], error)
        diagnostics = [{'line':int(m[1]),'column':int(m[2]),'text':m[3]} for m in
                       re.finditer(r'^playground\.ax:(\d+):(\d+): (.+)$',error,re.M)]
        functions = []
        if rc == 0 and mode == 'graph':
            try:
                functions = parse_graph(output)
            except ValueError as exc:
                return {'ok':False,'output':'','error':f'Cannot render typed graph: {exc}',
                        'diagnostics':[],'functions':[],'remarks':[]}
        return {'ok':rc==0, 'output':output if rc==0 else '', 'error':error if error else
                (f'Compiler exited with status {rc}' if rc else ''),
                'diagnostics':diagnostics,'functions':functions,'remarks':located}


class Handler(BaseHTTPRequestHandler):
    def setup(self):
        self.request.settimeout(10)
        super().setup()

    def log_message(self, *args):
        # Do not log source, content or browsing activity.
        pass

    def send_data(self, status, data, content_type):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',
                         "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; form-action 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, status, data):
        self.send_data(status, json.dumps(data, ensure_ascii=True).encode(), 'application/json; charset=utf-8')

    def allowed_host(self):
        return self.headers.get_all('Host') == [f'127.0.0.1:{self.server.server_port}']

    def do_GET(self):
        if not self.allowed_host():
            self.send_json(403,{'error':'invalid local host'})
        elif self.path == '/api/examples':
            self.send_json(200,self.server.inspector.examples)
        elif self.path in ASSET_TYPES:
            filename,content_type = ASSET_TYPES[self.path]
            data = (ASSETS/filename).read_bytes()
            if self.path == '/':
                data = data.replace(b'__AXIOM_SESSION_TOKEN__', self.server.token.encode())
            self.send_data(200,data,content_type)
        else:
            self.send_json(404,{'error':'not found'})

    def do_POST(self):
        origin = f'http://127.0.0.1:{self.server.server_port}'
        tokens = self.headers.get_all('X-Axiom-Token')
        if not (self.allowed_host() and self.headers.get_all('Origin') == [origin] and
                tokens and len(tokens)==1 and tokens[0].isascii() and
                secrets.compare_digest(tokens[0],self.server.token)):
            self.send_json(403,{'error':'local session required'})
            return
        if self.path != '/api/inspect':
            self.send_json(404,{'error':'not found'})
            return
        if self.headers.get_content_type() != 'application/json':
            self.send_json(415,{'error':'JSON required'})
            return
        lengths = self.headers.get_all('Content-Length')
        if (self.headers.get('Transfer-Encoding') or not lengths or len(lengths)!=1 or
                not lengths[0].isascii() or not lengths[0].isdigit()):
            self.send_json(400,{'error':'one bounded content length required'})
            return
        if len(lengths[0]) > 8 or int(lengths[0]) > MAX_REQUEST:
            self.send_json(413,{'error':'request too large'})
            return
        try:
            body = self.rfile.read(int(lengths[0]))
            if len(body) != int(lengths[0]):
                raise RequestError('incomplete request')
            self.send_json(200,self.server.inspector.inspect(json.loads(body, parse_int=bounded_integer)))
        except (RequestError, UnicodeError, json.JSONDecodeError, RecursionError):
            self.send_json(400,{'error':'invalid inspection request; choose an allowed mode and source size'})


def make_server(inspector, port):
    server = HTTPServer(('127.0.0.1',port), Handler)
    server.inspector = inspector
    server.token = secrets.token_hex(32)
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler', type=Path,
                        default=Path(os.environ.get('AXIOM_AXC', ROOT/'build/quickstart/axc')))
    parser.add_argument('--port', type=int, default=8765)
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error('port must be 0 through 65535')
    try:
        examples = {name:(ROOT/'examples'/f'{name}.ax').read_text()
                    for name in ('mean','parallel','fit','matvec','variance')}
        inspector = Inspector(args.compiler,examples)
        server = make_server(inspector,args.port)
    except (OSError,ValueError) as e:
        parser.error(str(e))
    print(f'Axiom playground: http://127.0.0.1:{server.server_port}',flush=True)
    print('Local inspection only. Press Ctrl-C to stop.',flush=True)
    try:
        with server:
            server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
