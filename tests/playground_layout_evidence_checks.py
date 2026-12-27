"""Check archived output dimensions, scroll and source provenance."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from playground_layout_evidence import validate


class LayoutBrowserEvidence(unittest.TestCase):
    def setUp(self):
        folder = ROOT/'metrics/verification'
        self.red,self.green = [json.loads((folder/f'layout-browser-{stage}.json').read_text())
                               for stage in ('red','green')]
        self.red_log,self.green_log = [(folder/f'layout-browser-{stage}.log').read_text()
                                      for stage in ('red','green')]

    def check(self):
        return validate(self.red,self.green,self.red_log,self.green_log)

    def test_complete(self):
        self.assertEqual(self.check(),(6,4))

    def test_output_changed(self):
        self.green['observations'][0]['output_sha256'] = '0'*64
        with self.assertRaisesRegex(ValueError,'layout browser'):
            self.check()

    def test_missing_workflow(self):
        self.green['observations'].pop()
        with self.assertRaisesRegex(ValueError,'layout browser'):
            self.check()

    def test_unreachable_output(self):
        self.green['observations'][0]['scroll']['offset'] = 0
        with self.assertRaisesRegex(ValueError,'layout browser'):
            self.check()

    def test_hidden_remark(self):
        self.green['observations'][0]['remark']['scrollTop'] = 0
        with self.assertRaisesRegex(ValueError,'layout browser'):
            self.check()

    def test_bad_dimensions(self):
        self.green['observations'][0]['after']['editorHeight'] = 9000
        with self.assertRaisesRegex(ValueError,'layout browser'):
            self.check()

    def test_wrong_provenance(self):
        self.green['source_hashes']['playground/style.css'] = '0'*64
        with self.assertRaisesRegex(ValueError,'layout browser'):
            self.check()

    def test_wrong_log(self):
        self.red_log = self.green_log
        with self.assertRaisesRegex(ValueError,'layout browser'):
            self.check()


if __name__ == '__main__':
    unittest.main()
