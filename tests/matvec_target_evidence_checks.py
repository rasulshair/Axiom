"""Corruption controls for matched explicit ISA timing evidence."""
from copy import deepcopy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'bench'), str(ROOT/'scripts')]
from matvec_target_evidence import load, report, validate


class MatvecTargetEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.path = ROOT/'metrics/verification/matvec-target-controls.json'
        cls.data = load(cls.path)

    def reject(self, mutate, error):
        candidate = deepcopy(self.data)
        mutate(candidate)
        with self.assertRaisesRegex(ValueError,error):
            validate(candidate,ROOT)

    def test_complete(self):
        self.assertEqual(len(validate(self.data,ROOT)),120)

    def test_report_retains_scope(self):
        text='\n'.join(report(self.data,ROOT))
        self.assertIn('Native cleanup/direct',text)
        self.assertIn('AVX2 cleanup/direct',text)
        self.assertIn('not a controlled comparison of two physical CPU models',text)
        self.assertIn('direct path remains the default',text)

    def test_wrong_compiler(self):
        self.reject(lambda d:d.update(compiler_sha256='a'*64),'compiler provenance')

    def test_wrong_target(self):
        self.reject(lambda d:d['rows'][15]['flags'].append('-march=native'),'target flags')

    def test_wrong_oracle(self):
        self.reject(lambda d:d['rows'][0]['samples'][0].update(stdout='0.1\n0\n'),
                    'full numerical output')

    def test_wrong_time(self):
        self.reject(lambda d:d['rows'][0]['samples'][0].update(kernel_seconds='1'),
                    'kernel time')

    def test_missing_sample(self):
        self.reject(lambda d:d['rows'][0]['samples'].pop(),'sample inventory')

    def test_order(self):
        self.reject(lambda d:d['rows'][0]['samples'][0].update(position=-1),'sample inventory')

    def test_failed_process(self):
        self.reject(lambda d:d['rows'][0]['samples'][0].update(returncode=1),'process result')

    def test_avx2_guard(self):
        self.reject(lambda d:d['rows'][15].update(no_wide_registers=False),'AVX2 register guard')

    def test_remarks(self):
        self.reject(lambda d:d['rows'][1].update(remarks_llvm_sha256='a'*64),'remarks')

    def test_count(self):
        self.reject(lambda d:d['rows'][1]['timed_counts'].update(packed_add=-1),'timed assembly')

    def test_baseline(self):
        self.reject(lambda d:d['rows'][1].update(binary_sha256='a'*64),'accepted/direct baseline')

    def test_duplicate_target_row(self):
        self.reject(lambda d:d['rows'].__setitem__(15,deepcopy(d['rows'][0])),'mode inventory')

    def test_chunk_digest(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/self.path.name
            value=json.loads(self.path.read_bytes())
            directory=path.with_suffix('')
            directory.mkdir()
            first=value['cases'][0]
            raw=(self.path.with_suffix('')/first['name']).read_bytes()
            (directory/first['name']).write_bytes(raw+b' ')
            path.write_text(json.dumps(value))
            with self.assertRaisesRegex(ValueError,'chunk digest'):
                load(path)

    def test_chunk_path(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/self.path.name
            value=json.loads(self.path.read_bytes())
            value['cases'][0]['name']='../outside.json'
            path.write_text(json.dumps(value))
            with self.assertRaisesRegex(ValueError,'chunk path'):
                load(path)


if __name__=='__main__':
    unittest.main()
