"""Controls must retain the logical SAXPY workload and reject damaged evidence."""
import copy
import gzip
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'bench'), str(ROOT/'scripts')]
from saxpy_padding_study import CASES, REPEATS, VARIANTS, expected, source, plan, MODES
from saxpy_padding_evidence import validate


class Controls(unittest.TestCase):
    def test_control_pairs(self):
        self.assertEqual(CASES, (('compact', 31, 31), ('storage', 32, 31), ('active', 32, 32)))
        for label, storage, active in CASES:
            for variant in VARIANTS:
                code = source(label, variant)
                self.assertIn(f'a: [f64; {storage}]', code)
                self.assertIn(f'for i in 0..{active} {{ b[i]', code)
                self.assertIn('for i in 0..31 { print(b[i]); }', code)
                if storage == 32:
                    self.assertIn('b[31] = 12345.0;', code)
                    self.assertIn('print(b[31]);', code)
                    self.assertIn('a[31] = bias as f64;', code)
                else:
                    self.assertNotIn('b[31]', code)
                    self.assertIn('print(12345.0);', code)
                if variant == 'runtime':
                    self.assertIn('if clock() < 0.0', code)
                else:
                    self.assertNotIn('if clock() < 0.0', code)

    def test_oracle(self):
        lines = expected().decode().splitlines()
        self.assertEqual(len(lines), 33)
        self.assertEqual(lines[0], str(-2 - 9*REPEATS))
        self.assertEqual(lines[-2:], ['12345', '0'])

    def test_plan(self):
        all_modes = {(v, case[0], mode) for v in VARIANTS for case in CASES for mode in MODES}
        for round_id in range(-1,10):
            order = plan(round_id)
            self.assertEqual(len(order), len(all_modes))
            self.assertEqual(set(order), all_modes)
        self.assertNotEqual(plan(0), plan(1))


class RawEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path = ROOT/'metrics/verification/saxpy-padding-control.json.gz'
        cls.record = json.loads(gzip.decompress(path.read_bytes()))

    def setUp(self):
        self.data = copy.deepcopy(self.record)

    def reject(self, message):
        with self.assertRaisesRegex(ValueError, message):
            validate(self.data, ROOT)

    def test_complete(self):
        self.assertEqual(len(validate(self.data, ROOT)), 24)

    def test_missing_observation(self):
        self.data['observations'].pop()
        self.reject('inventory/order')

    def test_wrong_guard(self):
        row = self.data['observations'][0]
        row['stdout'] = row['stdout'].replace('12345\n0\n', '12346\n0\n')
        self.reject('full output and sentinel')

    def test_nonzero_bias(self):
        row = self.data['observations'][0]
        row['stdout'] = row['stdout'][:-2] + '1\n'
        self.reject('full output and sentinel')

    def test_failed_process(self):
        self.data['observations'][0]['returncode'] = 1
        self.reject('unsuccessful process')

    def test_wrong_code_shape(self):
        self.data['cases'][0]['modes'][0]['counts']['scalar_fadd'] += 1
        self.reject('static counts')

    def test_wrong_flags(self):
        self.data['cases'][0]['modes'][0]['flags'].remove('-ffp-contract=off')
        self.reject('mode flags')

    def test_wrong_sample_time(self):
        self.data['observations'][0]['kernel_seconds'] = '0'
        self.reject('kernel time')

    def test_mismatched_source(self):
        self.data['cases'][0]['source_sha256'] = '0'*64
        self.reject('program hash')


if __name__ == '__main__':
    unittest.main()
