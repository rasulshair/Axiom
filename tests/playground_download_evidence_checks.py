"""Reject incomplete or altered archived source downloads and native outputs."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from playground_download_evidence import validate


class DownloadBrowserEvidence(unittest.TestCase):
    def setUp(self):
        folder = ROOT/'metrics/verification'
        self.red,self.green = [json.loads((folder/f'download-browser-{stage}.json').read_text())
                               for stage in ('red','green')]
        self.red_log,self.green_log = [(folder/f'download-browser-{stage}.log').read_text()
                                      for stage in ('red','green')]

    def check(self):
        return validate(self.red,self.green,self.red_log,self.green_log)

    def test_complete(self):
        self.assertEqual(self.check(),(2,4))

    def test_altered_download(self):
        self.green['observations'][0]['download_sha256'] = '0'*64
        with self.assertRaisesRegex(ValueError,'download browser'):
            self.check()

    def test_network_request(self):
        self.green['observations'][1]['requests_during_download'] = 1
        with self.assertRaisesRegex(ValueError,'download browser'):
            self.check()

    def test_changed_native_result(self):
        self.green['observations'][0]['runs'][1]['stdout'] = '12\n32\n53\n'
        with self.assertRaisesRegex(ValueError,'download browser'):
            self.check()

    def test_missing_compiler_route(self):
        self.green['observations'][0]['runs'].pop()
        with self.assertRaisesRegex(ValueError,'download browser'):
            self.check()

    def test_reset_changed_file(self):
        self.green['observations'][0]['reset_preserved_download'] = False
        with self.assertRaisesRegex(ValueError,'download browser'):
            self.check()

    def test_wrong_provenance(self):
        self.green['source_hashes']['playground/index.html'] = '0'*64
        with self.assertRaisesRegex(ValueError,'download browser'):
            self.check()

    def test_wrong_log(self):
        self.red_log = self.green_log
        with self.assertRaisesRegex(ValueError,'download browser'):
            self.check()

if __name__ == '__main__':
    unittest.main()
