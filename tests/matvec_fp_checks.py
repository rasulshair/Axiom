"""Reject incomplete or incorrect archived floating-point native outcomes."""
import copy
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from matvec_fp_evidence import validate

class FloatingPointEvidence(unittest.TestCase):
    def setUp(self):
        self.record=json.loads((ROOT/'metrics/verification/matvec-fp.json').read_text())

    def test_complete(self):
        self.assertEqual(validate(self.record),(6,66))

    def test_missing_case_or_mode(self):
        for patch in ('case','mode'):
            bad=copy.deepcopy(self.record)
            if patch=='case':bad['cases'].pop()
            else:bad['cases'][0]['modes'].pop('accepted-o0')
            with self.subTest(patch=patch),self.assertRaisesRegex(ValueError,'case count|mode inventory'):
                validate(bad)

    def test_source_and_expected(self):
        for key in ('source_sha256','expected'):
            bad=copy.deepcopy(self.record);bad['cases'][0][key]='incorrect'
            with self.subTest(key=key),self.assertRaisesRegex(ValueError,'case source|independent oracle'):
                validate(bad)

    def test_signed_zero_and_rounding(self):
        # A tolerance comparison would miss both an unwanted fused result
        # and loss of the sign bit in a zero.
        for output in ('0\n0\n0\n','-5.5511151231257827e-17\n-0\n0\n'):
            bad=copy.deepcopy(self.record);bad['cases'][0]['modes']['graph-slp']['stdout']=output
            with self.subTest(output=output),self.assertRaisesRegex(ValueError,'native f64 output'):
                validate(bad)

    def test_nan_not_finite(self):
        bad=copy.deepcopy(self.record)
        sample=next(r for r in bad['cases'] if r['pattern']=='special')
        sample['modes']['graph-slp']['stdout']='1\n-0\n0\ninf\n-inf\n0\n0\n'
        with self.assertRaisesRegex(ValueError,'native f64 output'):
            validate(bad)

    def test_failed_run(self):
        self.record['cases'][0]['modes']['graph-slp']['returncode']=1
        with self.assertRaisesRegex(ValueError,'native disposition'):
            validate(self.record)

if __name__=='__main__':unittest.main()
