"""Test the revision-pinned grouped browser evidence gate without Chromium."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from playground_grouped_evidence import validate


class GroupedBrowserEvidence(unittest.TestCase):
    def setUp(self):
        folder = ROOT/'metrics/verification'
        self.record = json.loads((folder/'playground-grouped-browser.json').read_text())
        self.log = (folder/'playground-grouped-browser.log').read_text()

    def test_complete(self):
        self.assertEqual(validate(self.record, self.log), (7, 5))

    def test_missing_inspection(self):
        self.record['observations'].pop()
        with self.assertRaisesRegex(ValueError, 'grouped browser'):
            validate(self.record, self.log)

    def test_wrong_column(self):
        self.record['observations'][1]['diagnostics'][0]['column'] -= 1
        with self.assertRaisesRegex(ValueError, 'grouped browser'):
            validate(self.record, self.log)

    def test_stale_repair_output(self):
        self.record['observations'][2]['output'] = 'stale'
        with self.assertRaisesRegex(ValueError, 'grouped browser'):
            validate(self.record, self.log)

    def test_consistently_changed_ir(self):
        for row in self.record['observations']:
            if row['ok']:
                row['output'] += '\n; changed\n'
        with self.assertRaisesRegex(ValueError, 'grouped browser'):
            validate(self.record, self.log)

    def test_wrong_revision(self):
        self.record['compiler_revision'] = '0'*40
        with self.assertRaisesRegex(ValueError, 'grouped browser'):
            validate(self.record, self.log)

    def test_nonlocal_request(self):
        self.record['external_requests'] = 1
        with self.assertRaisesRegex(ValueError, 'grouped browser'):
            validate(self.record, self.log)


if __name__ == '__main__':
    unittest.main()
