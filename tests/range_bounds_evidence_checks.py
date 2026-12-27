"""A counted-range report may not substitute archived data for live results."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from range_bounds_evidence import validate


class RangeBoundsEvidence(unittest.TestCase):
    def setUp(self):
        folder = ROOT/'metrics/verification'
        self.record = json.loads((folder/'range-bounds.json').read_text())
        self.detail = (folder/'release-detail.log').read_text()

    def check(self):
        return validate(self.record, self.detail)

    def test_complete(self):
        self.assertEqual(self.check(), (6, 84))

    def test_missing_reference(self):
        self.record['rows'] = [r for r in self.record['rows'] if r['route'] != 'reference']
        with self.assertRaisesRegex(ValueError, 'archived'):
            self.check()

    def test_wrong_trap_order(self):
        self.record['rows'][-1]['stdout'] = '20\n10\n'
        with self.assertRaisesRegex(ValueError, 'archived'):
            self.check()

    def test_wrong_binary(self):
        self.record['reference_sha256'] = '0'*64
        with self.assertRaisesRegex(ValueError, 'provenance'):
            self.check()

    def test_boolean_exit_status(self):
        self.record['rows'][0]['status'] = False
        with self.assertRaisesRegex(ValueError, 'archived'):
            self.check()

    def test_missing_live(self):
        self.detail = '\n'.join(line for line in self.detail.splitlines()
                                if not line.startswith('{"kind": "range-bounds"'))
        with self.assertRaisesRegex(ValueError, 'live results'):
            self.check()

    def test_duplicate_live(self):
        self.detail += '\n'+next(line for line in self.detail.splitlines()
                                  if line.startswith('{"kind": "range-bounds"'))
        with self.assertRaisesRegex(ValueError, 'live results'):
            self.check()


if __name__ == '__main__':
    unittest.main()
