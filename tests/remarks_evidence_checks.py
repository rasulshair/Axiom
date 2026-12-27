"""Reject fabricated source anchors and changed diagnostic artifacts."""
import copy
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from remarks_evidence import validate


class Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record=json.loads((ROOT/'metrics/verification/remarks-locations.json').read_text())

    def setUp(self):
        self.data=copy.deepcopy(self.record)

    def check(self):
        return validate(self.data,ROOT)

    def reject(self,why):
        with self.assertRaisesRegex(ValueError,why):
            self.check()

    def test_complete(self):
        self.assertEqual(self.check(),(5,56,24))

    def test_baseline_failed_for_expected_reason(self):
        self.data['red']['returncode']=0
        self.reject('red observation')

    def test_missing_initialization_anchor(self):
        row=self.data['green']['rows'][0]
        row['remarks']=[r.replace('source with spaces.ax:7:9','source with spaces.ax:8:9') for r in row['remarks']]
        self.reject('initialization source anchor')

    def test_unavailable_not_fabricated(self):
        self.data['green']['rows'][2]['remarks'][-1]=self.data['green']['rows'][2]['remarks'][-1].replace(
            '[source unavailable]','[source source with spaces.ax:9999:9]')
        self.reject('source anchor')

    def test_altered_artifact(self):
        self.data['comparisons'][0]['remarks_ir_sha256']='0'*64
        self.reject('changed LLVM IR')

    def test_missing_historical_comparison(self):
        self.data['comparisons'].pop()
        self.reject('comparison inventory')

    def test_new_example_does_not_expand_historical_archive(self):
        self.assertTrue((ROOT/'examples/variance.ax').is_file())
        self.assertFalse(any(row['file']=='examples/variance.ax' for row in self.data['comparisons']))
        self.assertEqual(self.check(),(5,56,24))

    def test_missing_level(self):
        self.data['level_comparisons'].pop()
        self.reject('level comparison inventory')

    def test_wrong_input(self):
        self.data['comparisons'][0]['source_sha256']='0'*64
        self.reject('comparison source')


if __name__=='__main__':
    unittest.main()
