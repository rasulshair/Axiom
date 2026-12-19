"""Detect corrupt or incomplete evidence for the existing boundary workload."""
import copy
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'bench'),str(ROOT/'scripts')]
from unroll_evidence import validate, hot_counts


class UnrollStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=json.loads((ROOT/'metrics/verification/unroll-bench.json').read_text())

    def reject(self,mutate,reason):
        data=copy.deepcopy(self.data)
        mutate(data)
        with self.assertRaisesRegex(ValueError,reason):
            validate(data,ROOT)

    def test_observations(self):
        rows,counts=validate(self.data,ROOT)
        self.assertEqual(len(rows),15)
        self.assertEqual(set(counts),{'cpp','direct','default','none','late'})

    def test_missing_workload(self):
        self.reject(lambda d:d['cases'].pop(),'inventory')

    def test_wrong_round(self):
        self.reject(lambda d:d['cases'][0]['samples'][0].update(round=8),'sample inventory')

    def test_wrong_oracle(self):
        self.reject(lambda d:d['cases'][0].update(expected_sha256='0'*64),'expected source and output')

    def test_wrong_output(self):
        self.reject(lambda d:d['cases'][0]['samples'][0].update(stdout_sha256='0'*64),'raw output')

    def test_changed_workload(self):
        self.reject(lambda d:d['sources'].update({'bench/boundary_bench.py':'0'*64}),'workload hashes')

    def test_wrong_policy(self):
        self.reject(lambda d:d['modes']['late'].append('--unchecked'),'schedule and flags')

    def test_changed_artifact(self):
        self.reject(lambda d:d['codegen']['late'].update(asm='corrupted'),'late asm')

    def test_count_only_timer_region(self):
        asm='vaddsd %xmm1, %xmm2\ncallq ax_clock\nvaddpd %ymm1,%ymm2\ncallq ax_clock\nvaddsd %xmm1,%xmm2'
        self.assertEqual(hot_counts(asm,'late'),{'scalar':0,'packed':1})

    def test_missing_timer(self):
        with self.assertRaisesRegex(ValueError,'timing region'):
            hot_counts('vaddpd %ymm1,%ymm2','late')


if __name__=='__main__':
    unittest.main()
