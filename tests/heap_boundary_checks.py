"""Reject mutations of actual heap-boundary comparison evidence."""
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from heap_boundaries_evidence import validate


class HeapBoundaryEvidence(unittest.TestCase):
    def setUp(self):
        self.record=json.loads((ROOT/'metrics/verification/heap-boundaries.json').read_text())
        self.detail=(ROOT/'metrics/verification/release-detail.log').read_text()

    def check(self):
        return validate(self.record,self.detail,ROOT)

    def test_complete(self):
        self.assertEqual(self.check(),(6,72,48))

    def test_missing_route(self):
        self.record['rows'].pop()
        with self.assertRaisesRegex(ValueError,'wrong source'):
            self.check()

    def test_bad_zero(self):
        self.record['rows'][0]['stdout']='9\n'
        with self.assertRaisesRegex(ValueError,'output or allocation'):
            self.check()

    def test_bad_lifetime(self):
        row=next(r for r in self.record['rows'] if r['kind']=='allocation-audit')
        row['stderr']=row['stderr'].replace('depth=1','depth=2',1)
        with self.assertRaisesRegex(ValueError,'allocation trace'):
            self.check()

    def test_wrong_observer(self):
        self.record['observer_sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'provenance'):
            self.check()

    def test_missing_live_checks(self):
        self.detail=''
        with self.assertRaisesRegex(ValueError,'live release results'):
            self.check()


if __name__=='__main__':
    unittest.main()
