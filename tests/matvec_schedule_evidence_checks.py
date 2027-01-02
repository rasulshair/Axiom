"""Reject corrupted matched rectangular schedule evidence."""
from copy import deepcopy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'bench'), str(ROOT/'scripts')]
from matvec_schedule_evidence import load, validate, report


class MatvecScheduleEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = ROOT/'metrics/verification/matvec-schedule.json'
        cls.data = load(cls.path)

    def check(self, value):
        return validate(value, ROOT)

    def reject(self, mutate, error):
        candidate = deepcopy(self.data)
        mutate(candidate)
        with self.assertRaisesRegex(ValueError, error):
            self.check(candidate)

    def test_complete(self):
        self.assertEqual(len(self.check(self.data)), 90)

    def test_cross_session_reversal_retained(self):
        text='\n'.join(report(self.data,ROOT))
        self.assertIn('Previous breadth|checked',text)
        self.assertIn('Current matched|checked',text)
        self.assertIn('Previous breadth|unchecked',text)
        self.assertIn('Current matched|unchecked',text)
        prior=json.loads((ROOT/'metrics/verification/late-cleanup-breadth.json').read_bytes())
        self.assertIn(prior['host']['cpu'],text)
        self.assertIn(self.data['host']['cpu'],text)

    def test_wrong_source(self):
        self.reject(lambda d:d['rows'][0].update(source_sha256='a'*64), 'source or oracle')

    def test_bad_compiler(self):
        self.reject(lambda d:d.update(compiler_sha256='a'*64), 'compiler provenance')

    def test_wrong_flag(self):
        self.reject(lambda d:d['rows'][1]['flags'].append('--unchecked'), 'flags')

    def test_bad_oracle(self):
        self.reject(lambda d:d['rows'][0]['samples'][0].update(stdout='0.01\n0\n'),
                    'full numerical output')

    def test_bad_process(self):
        self.reject(lambda d:d['rows'][0]['build'][0].update(returncode=1), 'process result')

    def test_wrong_statistic_input(self):
        self.reject(lambda d:d['rows'][0]['samples'][0].update(kernel_seconds='1'), 'kernel time')

    def test_missing_sample(self):
        self.reject(lambda d:d['rows'][0]['build'].pop(), 'sample inventory')

    def test_order(self):
        self.reject(lambda d:d['rows'][0]['samples'][0].update(position=-1), 'sample inventory')

    def test_binary_drift(self):
        self.reject(lambda d:d['rows'][0]['build'][0].update(binary_sha256='a'*64), 'repeat binary')

    def test_remarks_drift(self):
        self.reject(lambda d:d['rows'][1].update(remarks_llvm_sha256='a'*64), 'remarks')

    def test_wrong_count(self):
        self.reject(lambda d:d['rows'][1]['timed_counts'].update(packed_add=-1), 'timed assembly')

    def test_baseline_drift(self):
        def alter(d):
            for o in d['rows'][1]['build']:
                o['binary_sha256'] = 'a'*64
        self.reject(alter, 'accepted/direct baseline')

    def test_chunk_digest(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/self.path.name
            value = json.loads(self.path.read_bytes())
            directory = path.with_suffix('')
            directory.mkdir()
            first = value['cases'][0]
            raw=(self.path.with_suffix('')/first['name']).read_bytes()
            (directory/first['name']).write_bytes(raw+b' ')
            path.write_text(json.dumps(value))
            with self.assertRaisesRegex(ValueError,'chunk digest'):
                load(path)

    def test_chunk_path(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp)/self.path.name
            value = json.loads(self.path.read_bytes())
            value['cases'][0]['name'] = '../outside.json'
            path.write_text(json.dumps(value))
            with self.assertRaisesRegex(ValueError, 'chunk path'):
                load(path)


if __name__ == '__main__':
    unittest.main()
