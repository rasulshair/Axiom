"""Exercise the local inspection adapter and HTTP contract with a real compiler."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
from unittest.mock import patch
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from playground.server import Inspector, make_server, parse_graph, RequestError, MAX_SOURCE, bounded_run
from playground import server as backend

COMPILER = Path(sys.argv.pop(1)).resolve()
EXAMPLES = {
    'mean': 'fn main()->i64 { let mut s=0; for i in 0..4 {s=s+i;} print(s);return 0;}',
    'conditional': 'fn choose(a:bool,b:bool)->bool{return a||b;} fn main()->i64{return 0;}',
}
SOURCE = EXAMPLES['mean']


class InspectorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.adapter = Inspector(COMPILER, EXAMPLES)

    def inspect(self, source=SOURCE, mode='graph', passes='none', route='graph', level=0):
        return self.adapter.inspect(dict(source=source, mode=mode, passes=passes, route=route, level=level))

    def test_graph_and_back_edge(self):
        result = self.inspect()
        self.assertTrue(result['ok'])
        fn = result['functions'][0]
        self.assertEqual(fn['name'], 'main')
        self.assertTrue(any(e['kind']=='back' for e in fn['edges']))
        self.assertTrue(any(e['kind']=='true' for e in fn['edges']))
        self.assertTrue(any(e['kind']=='false' for e in fn['edges']))
        self.assertTrue(all(i['line'] == 1 for b in fn['blocks'] for i in b['instructions']))

    def test_no_label_single_block(self):
        r = self.inspect('fn main()->i64{return 0;}')
        self.assertEqual([b['id'] for b in r['functions'][0]['blocks']], ['bb0'])
        self.assertEqual(r['functions'][0]['edges'], [])

    def test_both_paths_and_passes(self):
        s = 'fn main()->i64{let mut x=1;x=2;return x;}'
        for stage in ('none','cprop','dse','both'):
            r = self.inspect(s, passes=stage)
            self.assertTrue(r['ok'])
            self.assertIn('fn main', r['output'])
        self.assertNotEqual(self.inspect(s)['output'], self.inspect(s, passes='both')['output'])
        for route in ('direct','graph'):
            for mode in ('llvm','asm'):
                r = self.inspect(s, mode=mode, route=route, level=3)
                self.assertTrue(r['ok'])
                self.assertIn('main', r['output'])
        for mode in ('check','liveness','parallel'):
            self.assertTrue(self.inspect(mode=mode)['ok'])

    def test_unroll_policy_is_explicit_and_restricted(self):
        from bench.boundary_bench import source
        program = source(32, 2048)
        base = dict(source=program, mode='llvm', route='graph', level=3, passes='both')
        results = {}
        for policy in ('default','none','late'):
            result = self.adapter.inspect(dict(base, unroll=policy))
            self.assertTrue(result['ok'], result['error'])
            self.assertIn('define', result['output'])
            results[policy] = result['output']
        self.assertNotEqual(results['default'], results['late'])
        self.assertEqual(self.adapter.inspect(base)['output'], results['default'])
        for policy in ('--unchecked', 'bogus', None, ['late']):
            with self.assertRaises(RequestError):
                self.adapter.inspect(dict(base, unroll=policy))
        for patch in ({'mode':'graph'}, {'mode':'check'}, {'route':'direct','passes':'none'}, {'level':0}):
            with self.assertRaises(RequestError):
                self.adapter.inspect(dict(base, **patch, unroll='late'))

    def test_slp_policy_is_explicit_and_restricted(self):
        from bench.boundary_bench import source
        base = dict(source=source(32,2048),mode='llvm',route='graph',level=3,passes='both')
        baseline = self.adapter.inspect(base)
        self.assertTrue(baseline['ok'])
        self.assertEqual(self.adapter.inspect(dict(base,slp=False)),baseline)
        enabled = self.adapter.inspect(dict(base,slp=True))
        self.assertTrue(enabled['ok'],enabled['error'])
        self.assertNotEqual(enabled['output'],baseline['output'])
        for policy in ('default','none','late'):
            result=self.adapter.inspect(dict(base,slp=True,unroll=policy))
            self.assertTrue(result['ok'],result['error'])
        for invalid in ('true',1,None,['--ir-slp']):
            with self.assertRaises(RequestError):
                self.adapter.inspect(dict(base,slp=invalid))
        for patch in ({'mode':'graph'}, {'mode':'check'}, {'route':'direct','passes':'none'},
                      {'level':0},{'level':1}):
            with self.assertRaises(RequestError):
                self.adapter.inspect(dict(base,**patch,slp=True))

    def test_located_remarks_are_opt_in_and_do_not_change_artifacts(self):
        from bench.boundary_bench import source
        base=dict(source=source(32,2048),mode='llvm',route='graph',level=3,passes='both')
        for mode in ('llvm','asm'):
            for route in ('graph','direct'):
                request=dict(base,mode=mode,route=route,passes='both' if route=='graph' else 'none')
                plain=self.adapter.inspect(request)
                self.assertEqual(self.adapter.inspect(dict(request,remarks=False)),plain)
                result=self.adapter.inspect(dict(request,remarks=True))
                self.assertTrue(result['ok'],result['error'])
                self.assertEqual(result['output'],plain['output'])
                self.assertFalse(result['error'])
                self.assertTrue(any(r['line']==2 and r['column']==38 and 'CantReorderFPOps' in r['text']
                                    for r in result['remarks']), result['remarks'])
                self.assertTrue(any(r['line']==7 and r['column']==9 for r in result['remarks']))
        self.assertEqual(plain['remarks'],[])
        for invalid in ('true',1,None,[]):
            with self.assertRaises(RequestError):
                self.adapter.inspect(dict(base,remarks=invalid))
        for setting in ({'mode':'graph'},{'mode':'check','passes':'none'},{'level':0}):
            with self.assertRaises(RequestError):
                self.adapter.inspect(dict(base,**setting,remarks=True))

    def test_remark_diagnostics_and_missing_location(self):
        base=dict(source='fn main()->i64{return 0;}',mode='llvm',route='direct',
                  level=3,passes='none',remarks=True)
        text=('loop-vectorize main Vectorized: known [source playground.ax:1:4]\n'
              'slp-vectorizer main Vectorized: unknown [source unavailable]\n'
              'loop-vectorize main MissedDetails: invalid [source playground.ax:99:1]\n'
              'compiler warning: retained\n')
        with patch.object(backend,'bounded_run',return_value=(0,'actual IR',text)):
            result=self.adapter.inspect(base)
        self.assertTrue(result['ok'])
        self.assertEqual(result['output'],'actual IR')
        self.assertEqual(result['error'],'compiler warning: retained\n')
        self.assertEqual([(r['line'],r['column']) for r in result['remarks']],
                         [(1,4),(None,None),(None,None)])
        self.assertIn('unknown',result['remarks'][1]['text'])
        utf8,_=backend.separate_remarks(
            'loop-vectorize main Vectorized: split [source playground.ax:1:2]\n'
            'loop-vectorize main Vectorized: end [source playground.ax:1:3]\n',
            'é')
        self.assertEqual([(r['line'],r['column']) for r in utf8],[(None,None),(None,None)])

        with patch.object(backend,'bounded_run',return_value=(1,'',text)):
            failed=self.adapter.inspect(base)
        self.assertFalse(failed['ok'])
        self.assertEqual(failed['remarks'],[])
        self.assertEqual(failed['error'],text)

    def test_eof_and_multibyte_diagnostics(self):
        from playground_coordinates_browser import cases
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'edit.ax'
            artifact = Path(folder)/'existing'
            for name, source, _, locations, _ in cases():
                with self.subTest(case=name):
                    path.write_bytes(source.encode('utf-8'))
                    artifact.write_bytes(b'keep')
                    expected = [{'line': line, 'column': col, 'text': 'error: '+msg}
                                for line, col, msg in locations]
                    baseline = subprocess.run([COMPILER, '--check', path], capture_output=True, timeout=8)
                    graph = subprocess.run([COMPILER, '--via-ir', path, '-o', artifact],
                                           capture_output=True, timeout=8)
                    self.assertEqual((baseline.returncode, baseline.stdout), (1, b''))
                    self.assertEqual((graph.returncode, graph.stdout, graph.stderr),
                                     (1, b'', baseline.stderr))
                    self.assertEqual(artifact.read_bytes(), b'keep')
                    for route in ('direct', 'graph'):
                        result = self.inspect(source, mode='llvm', route=route, level=3)
                        self.assertFalse(result['ok'])
                        self.assertEqual(result['diagnostics'], expected)
                        self.assertEqual(result['output'], '')
                        self.assertEqual(result['error'], baseline.stderr.decode().replace(str(path), 'playground.ax'))

    def test_bad_source_and_location(self):
        r = self.inspect('fn main()->i64 { return true; }')
        self.assertFalse(r['ok'])
        self.assertEqual(r['output'], '')
        self.assertEqual(r['diagnostics'][0]['line'], 1)
        self.assertEqual(r['diagnostics'][0]['column'], 25)
        self.assertIn('expected i64, got bool', r['error'])
        self.assertIn('playground.ax', r['error'])
        self.assertNotIn('/tmp/', r['error'])
        # A valid result still follows a failed compile.
        self.assertTrue(self.inspect()['ok'])

    def test_reject_execution_and_option_injection(self):
        for bad in (
            dict(source=SOURCE,mode='run',passes='none',route='graph',level=0),
            dict(source=SOURCE,mode='llvm',passes='--unchecked',route='graph',level=0),
            dict(source=SOURCE,mode='llvm',passes='none',route='direct',level=True),
            dict(source=SOURCE,mode='llvm',passes='dse',route='direct',level=0),
            dict(source='x'*(MAX_SOURCE+1),mode='graph',passes='none',route='graph',level=0),
            dict(source=SOURCE,mode='graph',passes='none',route='graph',level=0,filename='/etc/passwd'),
        ):
            with self.assertRaises(RequestError):
                self.adapter.inspect(bad)

    def test_graph_parser_fails_closed(self):
        for bad in (
            'fn main -> i64\nbb0:\n  goto bb99 @1:1\n',
            'fn main -> i64\nbb0:\n  %0: i64 = const 0 @1:1\n',
            'fn main -> i64\nbb0:\n  ret @1:1\nbb0:\n  ret @1:2\n',
        ):
            with self.assertRaises(ValueError):
                parse_graph(bad)


class ProcessBoundTests(unittest.TestCase):
    def test_output_cap(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(backend,'MAX_OUTPUT',1024):
            with self.assertRaisesRegex(ValueError,'output limit'):
                bounded_run([sys.executable,'-c','print("x"*4096)'],folder)

    def test_time_cap(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(backend,'TIMEOUT',0.1):
            with self.assertRaises(TimeoutError):
                bounded_run([sys.executable,'-c','while True: pass'],folder)


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = make_server(Inspector(COMPILER, EXAMPLES), 0)
        cls.url = f'http://127.0.0.1:{cls.server.server_port}'
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown(); cls.server.server_close(); cls.thread.join(5)

    def request(self, path, method='GET', headers=None, data=None):
        return urlopen(Request(self.url+path, data=data, headers=headers or {}, method=method), timeout=20)

    def post(self, payload, **headers):
        default = {'Content-Type':'application/json','Origin':self.url,
                   'X-Axiom-Token':self.server.token}
        default.update(headers)
        return self.request('/api/inspect', 'POST', default, json.dumps(payload).encode())

    def test_assets_examples_and_headers(self):
        with self.request('/') as response:
            self.assertEqual(response.headers['Cache-Control'], 'no-store')
            self.assertIn("default-src 'none'", response.headers['Content-Security-Policy'])
            self.assertIn(self.server.token.encode(), response.read())
        with self.request('/api/examples') as response:
            self.assertEqual(json.load(response), EXAMPLES)
        for path in ('/app.js','/style.css'):
            with self.request(path) as response:
                self.assertGreater(len(response.read()), 100)
        for path in ('/etc/passwd','/../server.py','/api/run','/style.css?file=server.py'):
            with self.assertRaises(HTTPError) as failure:
                self.request(path)
            self.assertEqual(failure.exception.code,404)

    def test_selected_parallel_proof_over_http(self):
        source=(ROOT/'examples/inspection/parallel_bound.ax').read_text()
        good=dict(source=source,mode='parallel',passes='none',route='graph',level=0)
        with self.post(good) as response:
            plain=json.load(response)
        self.assertTrue(plain['ok'])
        self.assertIn('serial: unproved fixed-shape bounds',plain['output'])
        with self.post(dict(good,passes='both')) as response:
            selected=json.load(response)
        self.assertTrue(selected['ok'])
        self.assertIn('graph passes: cprop,dse',selected['output'])
        self.assertIn('candidate, 17 elements; 0 read arrays, 1 write arrays',selected['output'])
        for text, reason in ((source.replace('upper = 17','upper = 18'),'unproved fixed-shape bounds'),
                             (source.replace('a[i] = i as f64','a[i] = a[i]'),'ownership or read/write independence')):
            with self.post(dict(good,source=text,passes='both')) as response:
                rejected=json.load(response)
            self.assertTrue(rejected['ok'])
            self.assertIn(reason,rejected['output'])
            self.assertIn('serial:',rejected['output'])
        for invalid in (dict(good,passes='--unchecked'),dict(good,passes='both',mode='check'),
                        dict(good,passes='both',unroll='late'),dict(good,passes='both',slp=True),
                        dict(good,passes='both',remarks=True),dict(good,passes='both',mode='run')):
            with self.assertRaises(HTTPError) as failure:
                self.post(invalid)
            self.assertEqual(failure.exception.code,400)

    def test_explicit_schedule_over_http(self):
        good = dict(source=SOURCE, mode='asm', passes='none', route='graph', level=3, unroll='late')
        with self.post(good) as response:
            result = json.load(response)
            self.assertTrue(result['ok'])
            self.assertIn('main', result['output'])
        for invalid in (dict(good,unroll='--unchecked'),dict(good,route='direct'),
                        dict(good,mode='parallel'),dict(good,level=0)):
            with self.assertRaises(HTTPError) as failure:
                self.post(invalid)
            self.assertEqual(failure.exception.code,400)

    def test_slp_over_http(self):
        good=dict(source=SOURCE,mode='asm',passes='none',route='graph',level=2,slp=True,unroll='none')
        with self.post(good) as response:
            self.assertTrue(json.load(response)['ok'])
        for invalid in (dict(good,slp='--unchecked'),dict(good,route='direct'),
                        dict(good,mode='parallel'),dict(good,level=1)):
            with self.assertRaises(HTTPError) as failure:
                self.post(invalid)
            self.assertEqual(failure.exception.code,400)

    def test_remarks_over_http(self):
        from bench.boundary_bench import source
        good=dict(source=source(32,2048),mode='llvm',passes='both',route='graph',level=3,remarks=True)
        with self.post(good) as response:
            result=json.load(response)
            self.assertTrue(result['ok'],result['error'])
            self.assertTrue(any(r['line']==2 and r['column']==38 for r in result['remarks']))
        for invalid in (dict(good,remarks='--unchecked'),dict(good,mode='run'),
                        dict(good,mode='graph'),dict(good,level=0)):
            with self.assertRaises(HTTPError) as failure:
                self.post(invalid)
            self.assertEqual(failure.exception.code,400)

    def test_only_same_origin_with_token_and_bounded_commands(self):
        good = dict(source=SOURCE, mode='graph', passes='none', route='graph', level=0)
        with self.post(good) as response:
            self.assertTrue(json.load(response)['ok'])
        for headers in (
            {'Origin':'http://evil.invalid'},
            {'X-Axiom-Token':'wrong'},
            {'X-Axiom-Token':'é'},
            {'Host':'evil.invalid'},
            {'Content-Type':'text/plain'},
        ):
            with self.assertRaises(HTTPError) as failure:
                self.post(good, **headers)
            self.assertIn(failure.exception.code,(403,415))
        with self.assertRaises(HTTPError) as failure:
            self.post(dict(good,mode='execute'))
        self.assertEqual(failure.exception.code,400)


if __name__=='__main__':
    unittest.main()
