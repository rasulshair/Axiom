"""Reject missing or corrupted real viewer population-variance evidence."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from playground_variance_evidence import validate


class VarianceViewerEvidence(unittest.TestCase):
    def setUp(self):
        folder = ROOT/'metrics/verification'
        self.red,self.green = [json.loads((folder/f'variance-viewer-{stage}.json').read_text())
                               for stage in ('red','green')]
        self.red_log,self.green_log = [(folder/f'variance-viewer-{stage}.log').read_text()
                                      for stage in ('red','green')]

    def check(self):
        return validate(self.red,self.green,self.red_log,self.green_log)

    def test_complete(self):
        self.assertEqual(self.check(),(2,4))

    def test_missing_example(self):
        self.green['examples'].remove('variance')
        with self.assertRaisesRegex(ValueError,'variance viewer'):
            self.check()

    def test_missing_edit(self):
        self.green['observations'].pop()
        with self.assertRaisesRegex(ValueError,'variance viewer'):
            self.check()

    def test_changed_oracle(self):
        self.green['observations'][1]['expected'] = '1000000000005\n13\n'
        with self.assertRaisesRegex(ValueError,'variance viewer'):
            self.check()

    def test_changed_native_result(self):
        self.green['observations'][0]['runs'][1]['stdout'] = '1000000000004\n0\n'
        with self.assertRaisesRegex(ValueError,'variance viewer'):
            self.check()

    def test_missing_native_route(self):
        self.green['observations'][0]['runs'].pop()
        with self.assertRaisesRegex(ValueError,'variance viewer'):
            self.check()

    def test_changed_provenance(self):
        self.green['source_hashes']['examples/variance.ax'] = '0'*64
        with self.assertRaisesRegex(ValueError,'variance viewer'):
            self.check()

    def test_browser_error(self):
        self.green['page_errors'] = ['unexpected error']
        with self.assertRaisesRegex(ValueError,'variance viewer'):
            self.check()

    def test_log(self):
        self.red_log = self.green_log
        with self.assertRaisesRegex(ValueError,'variance viewer'):
            self.check()


if __name__ == '__main__':
    unittest.main()
