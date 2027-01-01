"""Check browser archive completeness and same-binary evidence."""
from pathlib import Path
import json
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from playground_parallel_evidence import validate, validate_clean

class ParallelViewerEvidence(unittest.TestCase):
    def setUp(self):
        folder=ROOT/'metrics/verification'
        self.red=json.loads((folder/'parallel-viewer-red.json').read_text())
        self.green=json.loads((folder/'parallel-viewer-green.json').read_text())

    def test_archive(self):
        self.assertEqual(validate(self.red,self.green),(1,4))

    def test_clean_browser(self):
        folder=ROOT/'metrics/verification'
        record=json.loads((folder/'parallel-viewer-clean-browser.json').read_text())
        clean=json.loads((folder/'playground-slp-clean-20261231-parallel-viewer.json').read_text())
        validate_clean(record,self.green,clean)
        record['compiler_sha256']='f'*64
        with self.assertRaisesRegex(ValueError,'clean browser compiler'):
            validate_clean(record,self.green,clean)

    def test_revalidation(self):
        folder=ROOT/'metrics/verification'
        rerun=json.loads((folder/'parallel-viewer-revalidated-20270101.json').read_text())
        previous=json.loads((folder/'parallel-viewer-clean-browser.json').read_text())
        clean=json.loads((folder/'playground-slp-clean-20261231-parallel-viewer.json').read_text())
        validate_clean(rerun,self.green,clean)
        self.assertNotEqual(rerun['utc'],previous['utc'])
        self.assertEqual({k:v for k,v in rerun.items() if k!='utc'},
                         {k:v for k,v in previous.items() if k!='utc'})

    def test_binary(self):
        self.green['compiler_sha256']='a'*64
        with self.assertRaisesRegex(ValueError,'same binary/browser'):
            validate(self.red,self.green)

    def test_unrelated_source(self):
        self.green['source_hashes']['src/ir/parallel.cpp']='a'*64
        with self.assertRaisesRegex(ValueError,'source fingerprint delta'):
            validate(self.red,self.green)

    def test_disabled_selector(self):
        self.green['pass_selector_enabled']=False
        with self.assertRaisesRegex(ValueError,'browser/control state'):
            validate(self.red,self.green)

    def test_external_request(self):
        self.green['loopback_only']=False
        with self.assertRaisesRegex(ValueError,'browser/control state'):
            validate(self.red,self.green)

    def test_wrong_candidate(self):
        self.green['observations'][1]['output']=self.green['observations'][1]['output'].replace('17 elements','18 elements')
        with self.assertRaisesRegex(ValueError,'exact proof observations'):
            validate(self.red,self.green)

    def test_changed_trap_observation(self):
        self.green['observations'][3]=self.green['observations'][2]
        with self.assertRaisesRegex(ValueError,'exact proof observations'):
            validate(self.red,self.green)

if __name__=='__main__':
    unittest.main()
