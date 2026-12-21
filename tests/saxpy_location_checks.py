"""Check exact binary, source provenance and source-located remark archives."""
import copy
import gzip
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'bench')]
from saxpy_location_evidence import validate


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record=json.loads(gzip.decompress((ROOT/'metrics/verification/saxpy-source-locations.json.gz').read_bytes()))

    def setUp(self):
        self.data=copy.deepcopy(self.record)

    def reject(self, message):
        with self.assertRaisesRegex(ValueError,message):
            validate(self.data,ROOT)

    def test_complete(self):
        self.assertEqual(len(validate(self.data,ROOT)),30)

    def test_missing(self):
        self.data['rows'].pop()
        self.reject('inventory')

    def test_wrong_runtime(self):
        self.data['runtime_sha256']='0'*64
        self.reject('provenance')

    def test_wrong_binary(self):
        self.data['rows'][0]['binary_sha256']='0'*64
        self.reject('exact timed binary')

    def test_artifact_hash(self):
        self.data['rows'][0]['llvm_sha256']='0'*64
        self.reject('raw llvm')

    def test_unavailable_location(self):
        row=next(r for r in self.data['rows'] if any(e['region']=='unavailable' for e in r['remarks']))
        next(e for e in row['remarks'] if e['region']=='unavailable')['region']='kernel'
        self.reject('source classification')

    def test_counts(self):
        self.data['rows'][0]['whole_module_counts']['vector_fadd']=999
        self.reject('module counts')

    def test_missing_kernel_remark(self):
        row=self.data['rows'][0]
        row['remarks']=[e for e in row['remarks'] if e['region']!='kernel']
        self.reject('kernel location')


if __name__=='__main__':
    unittest.main()
