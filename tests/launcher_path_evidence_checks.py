"""Reject missing or altered archived and current launcher checks."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from launcher_path_evidence import validate


class LauncherPathEvidence(unittest.TestCase):
    def setUp(self):
        folder = ROOT/'metrics/verification'
        self.red,self.green = [json.loads((folder/f'launcher-path-{stage}.json').read_text())
                               for stage in ('red','green')]
        self.red_log,self.green_log = [(folder/f'launcher-path-{stage}.log').read_text()
                                      for stage in ('red','green')]
        self.detail = (folder/'release-detail.log').read_text()

    def check(self):
        return validate(self.red,self.green,self.red_log,self.green_log,self.detail)

    def test_complete(self):
        self.assertEqual(self.check(),(3,12))

    def test_missing_control(self):
        self.red['observations'].pop()
        with self.assertRaisesRegex(ValueError,'launcher path'):
            self.check()

    def test_wrong_output(self):
        self.green['observations'][1]['stdout'] = '1000000000004\n0\n'
        with self.assertRaisesRegex(ValueError,'launcher path'):
            self.check()

    def test_wrong_historical_provenance(self):
        self.green['launcher_sha256'] = '0'*64
        with self.assertRaisesRegex(ValueError,'launcher path'):
            self.check()

    def test_missing_relocated_install(self):
        self.detail = self.detail.replace('Bare relative AXIOM_AXC uses relocated installed compiler PASS','')
        with self.assertRaisesRegex(ValueError,'relocated install'):
            self.check()

    def test_missing_live(self):
        self.detail = '\n'.join(line for line in self.detail.splitlines()
                                if not line.startswith('{"kind": "launcher-path"'))
        with self.assertRaisesRegex(ValueError,'current live'):
            self.check()


if __name__ == '__main__':
    unittest.main()
