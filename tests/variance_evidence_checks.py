"""Check independent expected results and the saved variance observations."""
import json
from pathlib import Path
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from variance_example_evidence import validate

class VarianceEvidence(unittest.TestCase):
    def setUp(self):
        self.record=json.loads((ROOT/'metrics/verification/variance-example.json').read_text())
        self.detail=(ROOT/'metrics/verification/release-detail.log').read_text()

    def check(self):
        return validate(self.record,self.detail,ROOT)

    def test_complete(self):
        self.assertEqual(self.check(),(5,60))

    def test_bad_mean(self):
        self.record['rows'][0]['stdout']='1000000000000\n5\n'
        with self.assertRaisesRegex(ValueError,'wrong input'):
            self.check()

    def test_duplicate_case(self):
        self.record['rows'][1]=self.record['rows'][0]
        with self.assertRaisesRegex(ValueError,'wrong input'):
            self.check()

    def test_wrong_cpp(self):
        self.record['cpp']['stdout']='1000000000004\n0\n'
        with self.assertRaisesRegex(ValueError,r'independent C\+\+'):
            self.check()

    def test_no_live_checks(self):
        self.detail=''
        with self.assertRaisesRegex(ValueError,'live release results'):
            self.check()

if __name__=='__main__':
    unittest.main()
