"""Check that archived browser geometry cannot silently hide source targets."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from playground_scroll_evidence import validate


class ScrollBrowserEvidence(unittest.TestCase):
    def setUp(self):
        folder=ROOT/'metrics/verification'
        self.red,self.green=[json.loads((folder/f'scroll-browser-{stage}.json').read_text())
                             for stage in ('red','green')]
        self.red_log,self.green_log=[(folder/f'scroll-browser-{stage}.log').read_text()
                                     for stage in ('red','green')]

    def check(self):
        return validate(self.red,self.green,self.red_log,self.green_log)

    def test_complete(self):
        self.assertEqual(self.check(),(14,8))

    def test_false_visibility(self):
        self.green['observations'][0]['top']=0
        with self.assertRaisesRegex(ValueError,'scroll browser'):
            self.check()

    def test_missing_click(self):
        self.green['observations'].pop()
        with self.assertRaisesRegex(ValueError,'scroll browser'):
            self.check()

    def test_wrong_source(self):
        self.green['observations'][2]['label']='3:1 · error: expected i64, got bool'
        with self.assertRaisesRegex(ValueError,'scroll browser'):
            self.check()

    def test_wrong_provenance(self):
        self.green['source_hashes']['playground/app.js']='0'*64
        with self.assertRaisesRegex(ValueError,'scroll browser'):
            self.check()

    def test_wrong_log(self):
        self.red_log=self.green_log
        with self.assertRaisesRegex(ValueError,'scroll browser'):
            self.check()

if __name__=='__main__':
    unittest.main()
