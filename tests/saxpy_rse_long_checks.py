"""Audit actual long-repeat samples without treating ratios as acceptance gates."""
from copy import deepcopy
import gzip
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'bench'),str(ROOT/'scripts')]
from saxpy_rse_long_evidence import validate


class LongerRepeatEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder=ROOT/'metrics'/'verification'
        cls.raw=json.loads(gzip.decompress((folder/'saxpy-array-rse-long.json.gz').read_bytes()))
        cls.short=json.loads(gzip.decompress((folder/'saxpy-array-rse-timing.json.gz').read_bytes()))

    def check(self,raw):
        return validate(raw,self.short,ROOT)

    def test_complete(self):
        rows=self.check(self.raw)
        self.assertEqual(len(rows),8)
        self.assertEqual(sum(r['same_binary'] for r in rows.values()),3)

    def test_partial_pairs_rejected(self):
        raw=deepcopy(self.raw)
        raw['observations'].pop()
        with self.assertRaisesRegex(ValueError,'paired order'):
            self.check(raw)

    def test_mismatched_toolchain(self):
        raw=deepcopy(self.raw)
        raw['compiler_sha256']='a'*64
        with self.assertRaisesRegex(ValueError,'matched short control'):
            self.check(raw)

    def test_wrong_reference_output(self):
        raw=deepcopy(self.raw)
        raw['cases'][0]['reference']['stdout']=raw['cases'][0]['reference']['stdout'].replace('\n0\n','\n1\n')
        with self.assertRaisesRegex(ValueError,'full numerical output'):
            self.check(raw)

    def test_wrong_timed_output(self):
        raw=deepcopy(self.raw)
        raw['observations'][0]['stdout']+='1\n'
        with self.assertRaisesRegex(ValueError,'full numerical output'):
            self.check(raw)

    def test_changed_static_shape(self):
        raw=deepcopy(self.raw)
        raw['cases'][0]['modes'][0]['counts']['scalar_fadd']+=1
        with self.assertRaisesRegex(ValueError,'code shape'):
            self.check(raw)


if __name__=='__main__':
    unittest.main()
