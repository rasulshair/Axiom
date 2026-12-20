"""Independent stencil oracle checks and archive tamper regressions."""
import copy
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'tests')]
from ir_stencil_fp import CASES, MODES, canonical, model, inputs
from stencil_fp_evidence import validate


class Oracle(unittest.TestCase):
    def test_cancellation_order(self):
        case=CASES[0]
        # Center is zero; (large + 1) - large + 1 rounds to 1.
        self.assertEqual(model(*case)[4].hex(),(0.125).hex())
        self.assertNotEqual(canonical(model(*case)),canonical(model(*case,reordered=True)))

    def test_negative_zero(self):
        case=CASES[1]
        want=canonical(model(*case))
        self.assertIn('-0x0.0p+0',want)
        self.assertIn('0x0.0p+0',want)

    def test_subnormal_survives(self):
        want=model(*CASES[2])
        self.assertTrue(any(0<abs(x)<2.0**-1022 for x in want))
        self.assertTrue(any(x==0.0 for x in want))

    def test_boundary_unchanged_all_steps(self):
        for h,w,pattern,steps in CASES:
            initial=inputs(h,w,pattern)
            actual=model(h,w,pattern,steps)
            stride=(h+2)*(w+2)
            for t in range(steps):
                for i in range(h+2):
                    for j in range(w+2):
                        if i in (0,h+1) or j in (0,w+1):
                            with self.subTest(pattern=pattern,t=t,i=i,j=j):
                                self.assertEqual(canonical([actual[t*stride+i*(w+2)+j]]),
                                                 canonical([initial[i][j]]))


class Evidence(unittest.TestCase):
    def setUp(self):
        self.record=json.loads((ROOT/'metrics/verification/stencil-fp.json').read_text())

    def test_complete(self):
        self.assertEqual(validate(self.record),(len(CASES),len(CASES)*(len(MODES)+1)))

    def test_wrong_provenance(self):
        self.record['revision']=123
        with self.assertRaisesRegex(ValueError,'revision'):validate(self.record)

    def test_missing_mode_or_case(self):
        self.record['cases'][0]['modes'].pop('accepted-o0')
        with self.assertRaisesRegex(ValueError,'mode inventory'):validate(self.record)
        self.record['cases'].pop()
        with self.assertRaisesRegex(ValueError,'case inventory'):validate(self.record)

    def test_wrong_source_or_oracle(self):
        for key in ('source_sha256','expected'):
            bad=copy.deepcopy(self.record)
            bad['cases'][0][key]='incorrect'
            with self.subTest(key=key),self.assertRaisesRegex(ValueError,'case source|independent oracle'):
                validate(bad)

    def test_cancellation_changed(self):
        r=self.record['cases'][0]['modes']['graph-late']
        values=r['stdout'].splitlines()
        values[4]='0.25'
        r['stdout']='\n'.join(values)+'\n'
        with self.assertRaisesRegex(ValueError,'native f64 output'):validate(self.record)

    def test_signed_zero_changed(self):
        r=self.record['cases'][1]['modes']['graph-slp']
        values=r['stdout'].splitlines()
        index=next(i for i,x in enumerate(values) if x=='-0')
        values[index]='0'
        r['stdout']='\n'.join(values)+'\n'
        with self.assertRaisesRegex(ValueError,'native f64 output'):validate(self.record)

    def test_subnormal_flushed(self):
        r=self.record['cases'][2]['modes']['graph-none']
        values=r['stdout'].splitlines()
        index=next(i for i,x in enumerate(values) if 0<abs(float(x))<2.0**-1022)
        values[index]='0'
        r['stdout']='\n'.join(values)+'\n'
        with self.assertRaisesRegex(ValueError,'native f64 output'):validate(self.record)

    def test_nan_replaced(self):
        r=self.record['cases'][3]['modes']['graph-slp-late']
        values=r['stdout'].splitlines()
        index=next(i for i,x in enumerate(values) if 'nan' in x.lower())
        values[index]='0'
        r['stdout']='\n'.join(values)+'\n'
        with self.assertRaisesRegex(ValueError,'native f64 output'):validate(self.record)

    def test_failed_disposition(self):
        self.record['cases'][0]['modes']['direct-o3']['returncode']=1
        with self.assertRaisesRegex(ValueError,'native disposition'):validate(self.record)


if __name__=='__main__':unittest.main()
