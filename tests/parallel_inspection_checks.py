"""Reject altered proof-inspection native equivalence evidence."""
import gzip
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from parallel_inspection_evidence import validate


class ParallelInspectionEvidence(unittest.TestCase):
    def setUp(self):
        self.raw = json.loads(gzip.decompress(
            (ROOT/'metrics/verification/parallel-inspection-native.json.gz').read_bytes()))

    def test_real_archive(self):
        self.assertEqual(validate(self.raw), (6, 24, 16))

    def test_inventory(self):
        self.raw['pairs'].pop()
        with self.assertRaisesRegex(ValueError, 'paired inventory'):
            validate(self.raw)

    def test_flags(self):
        self.raw['pairs'][0]['flags'].append('--ir-cprop')
        with self.assertRaisesRegex(ValueError, 'paired inventory'):
            validate(self.raw)

    def test_roles(self):
        self.raw['pairs'][0]['observations'].reverse()
        with self.assertRaisesRegex(ValueError, 'paired roles'):
            validate(self.raw)

    def test_same_count_wrong_trap(self):
        row = next(r for r in self.raw['pairs'] if r['case'] == 'trap')
        for s in row['observations']:
            s['result'][2] = s['result'][2].replace('index 17', 'index 16')
        with self.assertRaisesRegex(ValueError, 'native oracle'):
            validate(self.raw)

    def test_reference_wrong_output(self):
        self.raw['references'][0]['result'][1] = '15\n'
        with self.assertRaisesRegex(ValueError, 'reference oracle'):
            validate(self.raw)

    def test_binary_mismatch(self):
        self.raw['pairs'][0]['observations'][1]['binary_sha256'] = 'f'*64
        with self.assertRaisesRegex(ValueError, 'native output changed'):
            validate(self.raw)

    def test_ir_mismatch(self):
        self.raw['pairs'][0]['observations'][1]['ir'] += '\n; changed\n'
        with self.assertRaisesRegex(ValueError, 'IR/assembly digest'):
            validate(self.raw)

    def test_invalid_source(self):
        del self.raw['source_sha256']['axiom']
        with self.assertRaisesRegex(ValueError, 'source provenance'):
            validate(self.raw)

    def test_changed_compiler(self):
        self.raw['compiler_sha256']['candidate'] = 'a'*64
        with self.assertRaisesRegex(ValueError, 'independent build provenance'):
            validate(self.raw)

    def test_duplicate_compiler(self):
        self.raw['compiler_sha256']['previous'] = self.raw['compiler_sha256']['candidate']
        with self.assertRaisesRegex(ValueError, 'compiler provenance'):
            validate(self.raw)


if __name__ == '__main__':
    unittest.main()
