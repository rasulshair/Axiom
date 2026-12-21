"""Exercise timing pair order and reject damaged evidence."""
from collections import Counter
import copy
import gzip
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'bench'),str(ROOT/'scripts')]
from saxpy_rse_timing import CASES, ROUNDS, order
from saxpy_rse_timing_evidence import validate


class Order(unittest.TestCase):
    def test_balance(self):
        count=Counter()
        for k in range(ROUNDS):
            result=list(order(k))
            self.assertEqual(len(set(result)),len(CASES)*2)
            for first,second in zip(result[::2],result[1::2]):
                self.assertEqual(first[:3],second[:3])
                self.assertNotEqual(first[3],second[3])
                count[first]+=1
        self.assertEqual(set(count.values()),{ROUNDS//2})
        self.assertEqual(len(count),len(CASES)*2)


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder=ROOT/'metrics/verification'
        cls.shape=(folder/'saxpy-array-rse.json.gz').read_bytes()
        cls.data=json.loads(gzip.decompress((folder/'saxpy-array-rse-timing.json.gz').read_bytes()))

    def test_valid(self):
        self.assertEqual(len(validate(self.data,self.shape,ROOT)),len(CASES))

    def test_wrong_output(self):
        record=copy.deepcopy(self.data)
        record['observations'][0]['stdout']+='0\n'
        with self.assertRaisesRegex(ValueError,'full output'):
            validate(record,self.shape,ROOT)

    def test_wrong_order(self):
        record=copy.deepcopy(self.data)
        record['observations'][0],record['observations'][1]=record['observations'][1],record['observations'][0]
        with self.assertRaisesRegex(ValueError,'inventory/order'):
            validate(record,self.shape,ROOT)

    def test_missing_sample(self):
        record=copy.deepcopy(self.data)
        record['observations'].pop()
        with self.assertRaisesRegex(ValueError,'inventory/order'):
            validate(record,self.shape,ROOT)

    def test_different_binary(self):
        record=copy.deepcopy(self.data)
        record['cases'][0]['modes'][1]['binary_sha256']='a'*64
        with self.assertRaisesRegex(ValueError,'matched executable'):
            validate(record,self.shape,ROOT)


from saxpy_rse_long_checks import LongerRepeatEvidence


if __name__=='__main__':
    unittest.main()
