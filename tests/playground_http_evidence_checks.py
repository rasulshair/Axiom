"""Reject damaged copies of the measured HTTP regression evidence."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from playground_http_evidence import validate


class PlaygroundHttpEvidence(unittest.TestCase):
    def setUp(self):
        folder = ROOT/'metrics/verification'
        self.record = json.loads((folder/'playground-http-regression.json').read_text())
        self.detail = (folder/'release-detail.log').read_text()

    def reject(self, message):
        with self.assertRaisesRegex(ValueError, message):
            validate(self.record, self.detail)

    def test_measured(self):
        self.assertEqual(validate(self.record, self.detail), (2, 13))

    def test_missing_live(self):
        self.detail = ''
        self.reject('live release')

    def test_missing_control(self):
        self.record['red']['rows'].pop()
        self.reject('baseline failure/control')

    def test_green_disconnect(self):
        self.record['green']['rows'][0]['status'] = None
        self.reject('candidate responses')

    def test_wrong_source(self):
        self.record['server_sha256'] = '0'*64
        self.reject('provenance')


if __name__ == '__main__':
    unittest.main()
