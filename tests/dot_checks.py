"""Exercise dot oracles and reject incomplete or altered measurement evidence."""
import copy
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'bench')]
from dot_bench import CASES, MODES, expected
from dot_evidence import validate, validate_codegen


class Oracle(unittest.TestCase):
    def test_small_shapes_and_tails(self):
        for n in (1,2,7,8,9,31,32,33):
            for repeats in (1,n-1,n,n+1,2*n+3):
                if repeats <= 0: continue
                a=[k%7-3 for k in range(n)]
                b=[k%11-5 for k in range(n)]
                total=0
                for i in range(repeats):
                    a[i%n]+=1
                    total+=sum(x*y for x,y in zip(a,b))
                with self.subTest(n=n,repeats=repeats):
                    self.assertEqual(expected(n,repeats),''.join(f'{v}\n' for v in (total,*a)).encode())

    def test_reject_invalid_or_inexact_shape(self):
        for n,r in ((0,1),(1,0),(True,1),(1,True),(3,2**53)):
            with self.subTest(n=n,repeats=r), self.assertRaises(ValueError):
                expected(n,r)


class Evidence(unittest.TestCase):
    def setUp(self):
        self.data=json.loads((ROOT/'metrics/verification/dot-bench.json').read_text())

    def test_complete(self):
        rows=validate(self.data,ROOT)
        self.assertEqual(len(rows),len(CASES))
        self.assertTrue(all(set(row['times'])==set(MODES) for row in rows))

    def test_missing_shape(self):
        self.data['cases'].pop()
        with self.assertRaisesRegex(ValueError,'case inventory'):
            validate(self.data,ROOT)

    def test_wrong_output(self):
        self.data['cases'][0]['mode_runs'][0]['samples'][0]['output_sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'warmup'):
            validate(self.data,ROOT)

    def test_wrong_source_and_accepted(self):
        for key in ('source_sha256','expected_sha256'):
            bad=copy.deepcopy(self.data)
            bad['cases'][0][key]='0'*64
            with self.subTest(key=key),self.assertRaisesRegex(ValueError,'source and oracle'):
                validate(bad,ROOT)
        self.data['cases'][0]['reference']['stdout_sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'output'):
            validate(self.data,ROOT)

    def test_wrong_mode_order(self):
        self.data['cases'][0]['mode_runs'].reverse()
        with self.assertRaisesRegex(ValueError,'mode order'):
            validate(self.data,ROOT)

    def test_codegen_capture(self):
        code=json.loads((ROOT/'metrics/verification/dot-codegen.json').read_text())
        self.assertEqual(len(validate_codegen(code,self.data,ROOT)),12)
        code['cases'][0]['modes']['cpp']['counts']['scalar_add']+=1
        with self.assertRaisesRegex(ValueError,'instruction counts'):
            validate_codegen(code,self.data,ROOT)

    def test_wrong_statistics(self):
        self.data['cases'][0]['mode_runs'][0]['hyperfine']['median']+=0.1
        with self.assertRaisesRegex(ValueError,'Hyperfine statistics'):
            validate(self.data,ROOT)


if __name__=='__main__':unittest.main()
