"""Reject missing or tampered native and shape evidence."""
import copy
import gzip
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'bench'),str(ROOT/'scripts')]
from array_rse_evidence import validate_paths,validate_shape,validate_stencil_llvm
from stencil_rse_shape import float_store_sites


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder=ROOT/'metrics/verification'
        cls.paths=json.loads((folder/'array-rse-paths.json').read_text())
        cls.shape=json.loads(gzip.decompress((folder/'saxpy-array-rse.json.gz').read_bytes()))
        cls.previous=(folder/'saxpy-redundant-store.json.gz').read_bytes()
        cls.stencil=json.loads(gzip.decompress((folder/'stencil-rse-llvm.json.gz').read_bytes()))

    def test_native(self):
        cases,runs=validate_paths(self.paths,ROOT)
        self.assertEqual(runs,cases*10)

    def test_missing_native_route(self):
        record=copy.deepcopy(self.paths)
        record['rows'].pop()
        with self.assertRaisesRegex(ValueError,'native case inventory'):
            validate_paths(record,ROOT)

    def test_wrong_native_oracle(self):
        record=copy.deepcopy(self.paths)
        record['rows'][0]['result'][1]='bad\n'
        with self.assertRaisesRegex(ValueError,'native case inventory'):
            validate_paths(record,ROOT)

    def test_missing_stencil_graph(self):
        record=copy.deepcopy(self.paths)
        record['stencil_graphs'].pop()
        with self.assertRaisesRegex(ValueError,'stencil graph inventory'):
            validate_paths(record,ROOT)

    def test_lost_stencil_index(self):
        record=copy.deepcopy(self.paths)
        graph=record['stencil_graphs'][0]
        graph['after']=graph['after'].replace('check_index dim=0','unchecked_index dim=0',1)
        with self.assertRaisesRegex(ValueError,'stencil index locations'):
            validate_paths(record,ROOT)

    def test_wrong_stencil_store(self):
        record=copy.deepcopy(self.paths)
        graph=record['stencil_graphs'][0]
        graph['after']=graph['after'].replace('array_store ','unexpected_store ',1)
        with self.assertRaisesRegex(ValueError,'stencil exact boundary store'):
            validate_paths(record,ROOT)

    def test_float_store_site_types(self):
        text='  store double %x, ptr %p\n  store <4 x double> %v, ptr %q\n  store i64 %i, ptr %p\n'
        self.assertEqual(float_store_sites(text),2)

    def test_stencil_llvm(self):
        self.assertEqual(len(validate_stencil_llvm(self.stencil,self.paths,ROOT)),8)

    def test_stencil_llvm_count(self):
        record=copy.deepcopy(self.stencil)
        record['rows'][0]['modes'][0]['float_store_sites']+=1
        with self.assertRaisesRegex(ValueError,'stencil LLVM store count'):
            validate_stencil_llvm(record,self.paths,ROOT)

    def test_stencil_llvm_artifact(self):
        record=copy.deepcopy(self.stencil)
        record['rows'][0]['modes'][0]['llvm']+='; changed\n'
        with self.assertRaisesRegex(ValueError,'stencil LLVM artifact'):
            validate_stencil_llvm(record,self.paths,ROOT)

    def test_shape(self):
        rows=validate_shape(self.shape,self.previous,ROOT)
        self.assertEqual(len(rows),16)

    def test_flag_off_identity(self):
        record=copy.deepcopy(self.shape)
        record['rows'][0]['modes'][0]['binary_sha256']='f'*64
        with self.assertRaisesRegex(ValueError,'flag-off binary'):
            validate_shape(record,self.previous,ROOT)

    def test_static_count(self):
        record=copy.deepcopy(self.shape)
        record['rows'][0]['modes'][1]['counts']['scalar_fadd']+=1
        with self.assertRaisesRegex(ValueError,'static counts'):
            validate_shape(record,self.previous,ROOT)

    def test_raw_artifact(self):
        record=copy.deepcopy(self.shape)
        record['rows'][0]['modes'][1]['llvm']['text']+='\n'
        with self.assertRaisesRegex(ValueError,'artifact llvm'):
            validate_shape(record,self.previous,ROOT)


if __name__=='__main__':
    unittest.main()
