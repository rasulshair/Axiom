"""Check the dyadic stencil oracle against independent rational arithmetic."""
import copy
from fractions import Fraction
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'scripts'), str(ROOT/'bench')]
from stencil_bench import CASES, MODES, expected, oracle_grid, initial, HEIGHT
from stencil_evidence import validate, validate_codegen


class Oracle(unittest.TestCase):
    def test_rational_reference(self):
        # Independent Fraction simulation, including corners and fixed edges.
        for height, width in ((1, 1), (2, 3), (3, 2), (3, 7)):
            for steps in (2, 4, 10):
                grid = [[Fraction(initial(i,j)) for j in range(width+2)]
                        for i in range(height+2)]
                for _ in range(steps):
                    new = [row[:] for row in grid]
                    for i in range(1,height+1):
                        for j in range(1,width+1):
                            new[i][j] = (grid[i][j]+sum(grid[x][y] for x,y in (
                                (i-1,j),(i+1,j),(i,j-1),(i,j+1)))/4)/2
                    grid=new
                scale=8**steps
                with self.subTest(height=height,width=width,steps=steps):
                    self.assertEqual(oracle_grid(height,width,steps),
                                     [[int(x*scale) for x in row] for row in grid])

    def test_every_fixed_boundary_and_nontrivial_interior(self):
        width, steps = 7, 10
        values=oracle_grid(HEIGHT,width,steps)
        for i in range(HEIGHT+2):
            for j in range(width+2):
                if i in (0,HEIGHT+1) or j in (0,width+1):
                    self.assertEqual(values[i][j],initial(i,j)*8**steps)
        self.assertNotEqual(values[1][1],initial(1,1)*8**steps)
        self.assertEqual(expected(width,steps),
                         ''.join(f'{x}\n' for row in values for x in row).encode())

    def test_invalid_dimensions_or_inexact_step_count(self):
        for h,w,s in ((0,1,2),(1,0,2),(1,True,2),(True,1,2),
                      (1,1,0),(1,1,3),(1,1,18),(1,1,True)):
            with self.subTest(h=h,w=w,s=s), self.assertRaises(ValueError):
                oracle_grid(h,w,s)


class Evidence(unittest.TestCase):
    def setUp(self):
        self.data=json.loads((ROOT/'metrics/verification/stencil-bench.json').read_text())

    def test_complete(self):
        rows=validate(self.data,ROOT)
        self.assertEqual([(r['n'],r['repeats']) for r in rows],list(CASES))
        self.assertTrue(all(set(r['times'])==set(MODES) for r in rows))

    def test_missing_width(self):
        self.data['cases'].pop()
        with self.assertRaisesRegex(ValueError,'case inventory'):
            validate(self.data,ROOT)

    def test_wrong_oracle_and_source(self):
        for key in ('expected_sha256','source_sha256'):
            bad=copy.deepcopy(self.data)
            bad['cases'][0][key]='0'*64
            with self.subTest(key=key),self.assertRaisesRegex(ValueError,'source and oracle'):
                validate(bad,ROOT)

    def test_wrong_output(self):
        self.data['cases'][0]['mode_runs'][0]['samples'][0]['output_sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'warmup'):
            validate(self.data,ROOT)

    def test_wrong_reference(self):
        self.data['cases'][0]['reference']['stdout_sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'output'):
            validate(self.data,ROOT)

    def test_wrong_mode_order(self):
        self.data['cases'][0]['mode_runs'].reverse()
        with self.assertRaisesRegex(ValueError,'mode order'):
            validate(self.data,ROOT)

    def test_codegen_static_shape_and_tampering(self):
        code=json.loads((ROOT/'metrics/verification/stencil-codegen.json').read_text())
        rows=validate_codegen(code,self.data,ROOT)
        self.assertEqual(len(rows),10)
        code['cases'][0]['modes']['graph-unchecked']['shape']['gather']+=1
        with self.assertRaisesRegex(ValueError,'instruction counts'):
            validate_codegen(code,self.data,ROOT)

    def test_codegen_outlined_body_missing(self):
        from stencil_codegen import shape
        with self.assertRaisesRegex(ValueError,'outlined step missing'):
            shape('\tcallq\tax_clock@PLT\n\tcallq\tax.step\n\tcallq\tax_clock@PLT\n')

    def test_wrong_statistics(self):
        self.data['cases'][0]['mode_runs'][0]['hyperfine']['median']+=0.1
        with self.assertRaisesRegex(ValueError,'Hyperfine statistics'):
            validate(self.data,ROOT)


if __name__=='__main__':unittest.main()
