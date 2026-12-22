"""Reject incomplete or incorrect generated proof evidence."""
import copy
import gzip
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'bench'),str(ROOT/'scripts')]
from array_rse_generated_evidence import validate
from ir_array_rse_generated import SEEDS,CLASSES


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record=json.loads(gzip.decompress((ROOT/'metrics/verification/array-rse-generated.json.gz').read_bytes()))

    def test_verified(self):
        self.assertEqual(validate(self.record,ROOT),(len(SEEDS),len(SEEDS)*len(CLASSES),len(SEEDS)*10))

    def test_missing(self):
        data=copy.deepcopy(self.record)
        data['rows'].pop()
        with self.assertRaisesRegex(ValueError,'seed inventory'):
            validate(data,ROOT)

    def test_wrong_result(self):
        data=copy.deepcopy(self.record)
        data['rows'][0]['results'][0]['stdout']+='1\n'
        with self.assertRaisesRegex(ValueError,'native oracle'):
            validate(data,ROOT)

    def test_lost_check(self):
        data=copy.deepcopy(self.record)
        data['rows'][0]['optimized_graph']=data['rows'][0]['optimized_graph'].replace('check_index ','changed ',1)
        with self.assertRaisesRegex(ValueError,'index-check count'):
            validate(data,ROOT)


if __name__=='__main__':
    unittest.main()
