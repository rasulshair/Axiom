"""Check remeasurement evidence, rejection of omissions and tampered observations."""
import copy
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'bench')]
from boundary_hyperfine_evidence import validate
from dot_checks import Oracle as DotOracle, Evidence as DotEvidence
from stencil_checks import Oracle as StencilOracle, Evidence as StencilEvidence

class BoundaryHyperfine(unittest.TestCase):
    def setUp(self):
        self.data=json.loads((ROOT/'metrics/verification/boundary-hyperfine.json').read_text())
    def test_complete(self):
        self.assertEqual(len(validate(self.data,ROOT)),15)
    def test_missing_case(self):
        self.data['cases'].pop()
        with self.assertRaisesRegex(ValueError,'case inventory'):validate(self.data,ROOT)
    def test_missing_host_metadata(self):
        for key in ('logical_cpus','visible_mem_kib','llvm','hyperfine'):
            bad=copy.deepcopy(self.data);del bad['host'][key]
            with self.subTest(key=key),self.assertRaisesRegex(ValueError,'complete host metadata'):
                validate(bad,ROOT)
    def test_missing_measurement(self):
        self.data['cases'][0]['mode_runs'][0]['hyperfine']['times'].pop()
        with self.assertRaisesRegex(ValueError,'Hyperfine samples'):validate(self.data,ROOT)
    def test_wrong_statistics(self):
        self.data['cases'][0]['mode_runs'][0]['hyperfine']['median']+=0.1
        with self.assertRaisesRegex(ValueError,'Hyperfine statistics'):validate(self.data,ROOT)
    def test_unmatched_accepted_binary(self):
        self.data['cases'][0]['reference']['binary_sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'accepted binary'):validate(self.data,ROOT)
    def test_wrong_full_output(self):
        self.data['cases'][0]['mode_runs'][0]['samples'][-1]['output_sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'output'):validate(self.data,ROOT)
    def test_duplicate_mode(self):
        runs=self.data['cases'][0]['mode_runs'];runs[-1]=runs[0]
        with self.assertRaisesRegex(ValueError,'mode order'):validate(self.data,ROOT)

if __name__=='__main__':unittest.main()
