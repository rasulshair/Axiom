"""Audit the recorded red/green path regression and separate live checks."""
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from literal_path_evidence import validate


class LiteralPathEvidence(unittest.TestCase):
    def setUp(self):
        self.record=json.loads((ROOT/'metrics/verification/literal-path-regression.json').read_text())
        self.detail=(ROOT/'metrics/verification/release-detail.log').read_text()

    def check(self):
        return validate(self.record,self.detail,ROOT)

    def replace_row(self,run,index,**changes):
        rows=[json.loads(line) for line in self.record[run]['stdout'].splitlines()]
        rows[index].update(changes)
        self.record[run]['stdout']='\n'.join(json.dumps(row,sort_keys=True) for row in rows)+'\n'

    def test_complete(self):
        self.assertEqual(self.check(),(18,32))

    def test_missing_failure(self):
        self.replace_row('baseline_run',0,returncode=0)
        with self.assertRaisesRegex(ValueError,'baseline failure'):
            self.check()

    def test_wrong_bytes(self):
        self.replace_row('candidate_run',0,sha256='0'*64)
        with self.assertRaisesRegex(ValueError,'candidate or control output'):
            self.check()

    def test_mode(self):
        self.replace_row('candidate_run',0,permissions=0o755)
        with self.assertRaisesRegex(ValueError,'cleanup and permission ceiling'):
            self.check()

    def test_leaked_temp(self):
        self.replace_row('candidate_run',0,cleaned=False)
        with self.assertRaisesRegex(ValueError,'cleanup and permission ceiling'):
            self.check()

    def test_wrong_reference(self):
        for i in range(4):
            self.replace_row('candidate_run',i,sha256='0'*64,reference_sha256='0'*64)
        with self.assertRaisesRegex(ValueError,'baseline/candidate artifact identity'):
            self.check()

    def test_no_live_gate(self):
        self.detail=''
        with self.assertRaisesRegex(ValueError,'observation inventory'):
            self.check()


if __name__=='__main__':
    unittest.main()
