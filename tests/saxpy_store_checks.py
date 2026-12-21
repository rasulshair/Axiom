"""Verify the redundant-store controls and reject damaged code-shape evidence."""
import copy
import gzip
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'bench'),str(ROOT/'scripts')]
from saxpy_store_study import VARIANTS, STORES, source, expected
from saxpy_store_evidence import validate


class Controls(unittest.TestCase):
    def test_controls(self):
        for v in VARIANTS:
            for a,b in STORES:
                program=source(v,a,b)
                self.assertIn('for i in 0..32 {\n        a[i]',program)
                self.assertIn('for i in 0..32 { print(b[i]); }',program)
                self.assertEqual('    a[31] = bias as f64;' in program,a)
                self.assertEqual('    b[31] = -1.0;' in program,b)
        self.assertTrue(expected().endswith(b'-1\n0\n'))


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record=json.loads(gzip.decompress((ROOT/'metrics/verification/saxpy-redundant-store.json.gz').read_bytes()))

    def setUp(self):
        self.data=copy.deepcopy(self.record)

    def reject(self, message):
        with self.assertRaisesRegex(ValueError,message):
            validate(self.data,ROOT)

    def test_complete(self):
        self.assertEqual(len(validate(self.data,ROOT)),40)

    def test_missing_case(self):
        self.data['rows'].pop()
        self.reject('case inventory')

    def test_wrong_source(self):
        self.data['rows'][0]['source_sha256']='0'*64
        self.reject('program hash')

    def test_wrong_flags(self):
        self.data['rows'][0]['modes'][-1]['flags'].remove('--ir-slp')
        self.reject('mode flags')

    def test_wrong_graph(self):
        self.data['rows'][0]['graph']['text']+='array_store '
        self.reject('artifact graph')

    def test_bad_counts(self):
        self.data['rows'][0]['modes'][-1]['counts']['scalar_fadd']+=1
        self.reject('static counts')

    def test_wrong_output(self):
        from boundary_bench import digest
        art=self.data['rows'][0]['modes'][0]['output']
        art['text']=art['text'][:-2]+'1\n'
        art['sha256']=digest(art['text'].encode())
        self.reject('full output')


if __name__=='__main__':
    unittest.main()
