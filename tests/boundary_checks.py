"""Check the matched boundary workload and fail-closed evidence replay."""
import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'bench'))
import boundary_bench as bench
sys.path.insert(0, str(ROOT / 'scripts'))
import boundary_evidence as evidence


class Workload(unittest.TestCase):
    def test_full_signed_oracle(self):
        # a=[-3,-2,-1,0,1,2,3,-3], b=[-2,-1,0,1,2,-2,-1,0]
        self.assertEqual(bench.expected(8, 2), b'-20\n-13\n-6\n1\n8\n10\n17\n-18\n')

    def test_wrong_output_is_rejected_even_with_equal_sum(self):
        good = bench.expected(8, 2)
        lines = good.splitlines()
        lines[0], lines[1] = lines[1], lines[0]
        with self.assertRaisesRegex(ValueError, 'output'):
            bench.parse_output(b'0.01\n' + b'\n'.join(lines) + b'\n', good)
        self.assertEqual(bench.parse_output(b'0.01\n' + good, good), '0.01')

    def test_non_positive_nonfinite_and_truncated(self):
        good = bench.expected(8, 2)
        for bad in (b'0\n'+good, b'-1\n'+good, b'nan\n'+good,
                    b'inf\n'+good, b'0.01\n'+good[:-1]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                bench.parse_output(bad, good)

    def test_cases_are_distinct_and_bracket_boundaries(self):
        pairs = bench.CASES
        self.assertEqual(len(pairs), len(set(pairs)))
        for triple in ((7, 8, 9), (31,32,33), (2047,2048,2049),
                       (8191,8192,8193), (32767,32768,32769)):
            reps = {dict(pairs)[n] for n in triple}
            self.assertEqual(len(reps), 1)


class RecordedEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.record = json.loads((ROOT / 'metrics/verification/boundary-bench.json').read_text())

    def reject(self, mutate, reason):
        record = copy.deepcopy(self.record)
        mutate(record)
        with self.assertRaisesRegex(ValueError, reason):
            evidence.validate(record, ROOT)

    def test_verified_record(self):
        self.assertEqual(len(evidence.validate(self.record, ROOT)), len(bench.CASES))

    def test_missing_case(self):
        self.reject(lambda r: r['cases'].pop(), 'case inventory')

    def test_wrong_output(self):
        self.reject(lambda r: r['cases'][0]['samples'][0].update(output_sha256='0'*64), 'output')

    def test_missing_round(self):
        self.reject(lambda r: r['cases'][0]['samples'].pop(), 'sample inventory')

    def test_wrong_order(self):
        self.reject(lambda r: r['cases'][0]['samples'][0].update(position=1), 'sample inventory')

    def test_wrong_source(self):
        self.reject(lambda r: r['cases'][0].update(source_sha256='0'*64), 'source')

    def test_bad_time(self):
        self.reject(lambda r: r['cases'][0]['samples'][0].update(kernel_seconds='nan'), 'timing')

    def test_failed_process(self):
        self.reject(lambda r: r['cases'][0]['samples'][0].update(returncode=2), 'exit')

    def test_unmatched_flags(self):
        self.reject(lambda r: r['modes']['cpp'].append('-ffast-math'), 'flags')

    def test_changed_reference(self):
        self.reject(lambda r: r['cases'][0]['reference'].update(output_sha256='f'*64), 'reference')


if __name__ == '__main__':
    unittest.main()
