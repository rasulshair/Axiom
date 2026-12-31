"""Reject changed records of the composed serial proof and scheduling study."""
import gzip
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from array_rse_composed_evidence import validate


class ComposedArrayRSEEvidence(unittest.TestCase):
    def setUp(self):
        self.data=json.loads(gzip.decompress((ROOT/'metrics/verification/array-rse-composed.json.gz').read_bytes()))

    def reject(self,message):
        with self.assertRaisesRegex(ValueError,message):validate(self.data,ROOT)

    def test_complete(self):
        self.assertEqual(validate(self.data,ROOT),(47,188,20))

    def test_missing_live_case(self):
        with self.assertRaisesRegex(ValueError,'live composed test results'):
            validate(self.data,ROOT,'')

    def test_missing_case(self):
        self.data['rows'].pop();self.reject('case inventory')

    def test_missing_mode(self):
        self.data['rows'][0]['observations'].pop();self.reject('route inventory')

    def test_wrong_mode(self):
        self.data['rows'][0]['observations'][-1]['flags'].remove('--ir-slp');self.reject('flags')

    def test_changed_output(self):
        self.data['rows'][0]['observations'][-1]['result'][1]+='1\n';self.reject('native oracle')

    def test_wrong_trap(self):
        row=next(x for x in self.data['rows'] if x['name']=='bounds')
        row['observations'][-1]['result'][2]='';self.reject('native oracle')

    def test_changed_proof(self):
        self.data['rows'][0]['removed']=0;self.reject('case identity')

    def test_changed_graph(self):
        self.data['rows'][0]['after']+='\n';self.reject('graph fingerprint')

    def test_empty_graph_with_matching_hash(self):
        from hashlib import sha256
        row=next(x for x in self.data['rows'] if x['name']=='empty')
        for name in ('before','after'):
            row[name]='';row[name+'_sha256']=sha256(b'').hexdigest()
        self.reject('graph fingerprint')

    def test_empty_llvm_with_matching_hash(self):
        from hashlib import sha256
        row=self.data['rows'][0]['observations'][-1]
        row['raw_ir']='not LLVM';row['ir_sha256']=sha256(b'not LLVM').hexdigest()
        self.reject('LLVM fingerprint')

    def test_changed_ir(self):
        self.data['rows'][0]['observations'][-1]['raw_ir']+='\n';self.reject('LLVM fingerprint')

    def test_wrong_source(self):
        self.data['sources']['tests/ir_array_rse.py']='0'*64;self.reject('source provenance')

    def test_changed_provenance(self):
        self.data['provenance']['reference_revision']='0'*40;self.reject('installation provenance')

if __name__=='__main__':
    unittest.main()
