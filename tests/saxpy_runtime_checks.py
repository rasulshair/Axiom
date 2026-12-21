"""Test the initialization control and reject damaged evidence."""
import copy
import gzip
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'bench')]
from saxpy_runtime_control import CASES, VARIANTS, expected, source
from saxpy_runtime_evidence import validate


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.saved=json.loads((ROOT/'metrics/verification/saxpy-runtime-control.json').read_text())
        cls.raw=json.loads(gzip.decompress((ROOT/'metrics/verification/saxpy-runtime-codegen.json.gz').read_bytes()))

    def setUp(self):
        self.data=copy.deepcopy(self.saved)
        self.codegen=copy.deepcopy(self.raw)

    def check(self):
        return validate(self.data,self.codegen,ROOT)

    def reject(self,why):
        with self.assertRaisesRegex(ValueError,why):
            self.check()

    def test_exact_oracle_and_marker(self):
        for n,repeats in ((7,3),(8,5),(9,4)):
            b=[i%5-2 for i in range(n)]
            for _ in range(repeats):
                b=[v+3*(i%7-3) for i,v in enumerate(b)]
            self.assertEqual(expected(n,repeats),''.join(f'{v}\n' for v in [*b,0]).encode())
            self.assertIn('print(bias);',source(n,repeats,'constant'))
            self.assertIn('if clock() < 0.0',source(n,repeats,'runtime'))

    def test_complete(self):
        rows,counts=self.check()
        self.assertEqual(list(rows),list(VARIANTS))
        self.assertEqual([len(rows[v]) for v in VARIANTS],[len(CASES)]*2)
        self.assertEqual(len(counts),24)

    def test_missing_variant(self):
        del self.data['cohorts']['runtime']
        self.reject('variant inventory')

    def test_wrong_interleaving(self):
        self.data['run_order'].reverse()
        self.reject('variant interleaving')

    def test_mismatched_provenance(self):
        self.data['cohorts']['runtime']['compiler_sha256']='0'*64
        self.reject('mismatched cohort provenance')

    def test_wrong_source(self):
        self.data['cohorts']['runtime']['cases'][0]['source_sha256']='0'*64
        self.reject('source and oracle')

    def test_wrong_accepted_artifact(self):
        self.data['cohorts']['runtime']['cases'][0]['reference']['binary_sha256']='0'*64
        self.reject('accepted binary')

    def test_wrong_zero_marker_or_full_output(self):
        self.data['cohorts']['runtime']['cases'][0]['mode_runs'][0]['samples'][0]['output_sha256']='0'*64
        self.reject('warmup')

    def test_wrong_statistics(self):
        self.data['cohorts']['runtime']['cases'][0]['mode_runs'][0]['hyperfine']['median']+=0.1
        self.reject('Hyperfine statistics')

    def test_missing_codegen(self):
        self.codegen.pop()
        self.reject('codegen inventory')

    def test_wrong_ir_hash(self):
        self.codegen[0]['llvm']+='\n'
        self.reject('llvm hash')

    def test_wrong_static_counts(self):
        self.codegen[0]['counts']['scalar_fadd']+=1
        self.reject('static IR counts')


if __name__=='__main__':
    unittest.main()
