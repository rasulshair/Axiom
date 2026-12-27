"""Release replay must reject damaged long-expression observations."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
import collect_metrics as metrics


class LongExpressionEvidence(unittest.TestCase):
    def setUp(self):
        folder = ROOT/'metrics/verification'
        self.record = json.loads((folder/'long-expressions.json').read_text())
        self.detail = (folder/'release-detail.log').read_text()

    def check(self):
        return metrics.validate_long_expressions(self.record, self.detail)

    def reject(self, reason):
        with self.assertRaisesRegex(ValueError, reason):
            self.check()

    def test_complete(self):
        self.assertEqual(self.check(), (4, 4, 16))

    def test_missing_candidate_mode(self):
        self.record['candidate'].pop()
        self.reject('candidate')

    def test_duplicate_candidate_mode(self):
        self.record['candidate'][1] = self.record['candidate'][0]
        self.reject('candidate')

    def test_incorrect_candidate_oracle(self):
        self.record['candidate'][0]['stdout'] = 'incorrect\n'
        self.reject('candidate')

    def test_replaced_source(self):
        self.record['candidate'][0]['source_sha256'] = '0'*64
        self.reject('candidate')

    def test_missing_sanitizer_diagnostic(self):
        self.record['baseline'][0]['compile_stderr'] = 'compilation failed'
        self.reject('baseline')

    def test_baseline_control_did_not_pass(self):
        self.record['baseline'][4]['stdout'] = 'incorrect\n'
        self.reject('baseline')

    def test_missing_live_mode(self):
        self.detail = self.detail.replace('grouped-addition direct -O0 PASS\n', '')
        self.reject('live release')

    def test_duplicate_live_mode(self):
        self.detail += '\ngrouped-addition direct -O0 PASS\n'
        self.reject('live release')

    def test_wrong_baseline(self):
        self.record['baseline_revision'] = '0'*40
        self.reject('provenance')


if __name__ == '__main__':
    unittest.main()
