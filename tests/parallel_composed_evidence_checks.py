"""Reject incorrect combined scalar/schedule native evidence."""
import gzip
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from parallel_composed_evidence import validate
from parallel_float_edges import digest


class ParallelComposedEvidence(unittest.TestCase):
    def setUp(self):
        path = ROOT / 'metrics/verification/parallel-composed.json.gz'
        self.record = json.loads(gzip.decompress(path.read_bytes()))

    def test_complete(self):
        self.assertEqual(validate(self.record), (14, 56, 7))

    def test_missing_observation(self):
        self.record['records'].pop()
        with self.assertRaisesRegex(ValueError, 'inventory'):
            validate(self.record)

    def test_duplicate_observation(self):
        self.record['records'][-1] = self.record['records'][0]
        with self.assertRaisesRegex(ValueError, 'inventory'):
            validate(self.record)

    def test_missing_scalar_pass(self):
        row = next(r for r in self.record['records'] if r['mode'] == 'parallel-all')
        row['flags'].remove('--ir-dse')
        with self.assertRaisesRegex(ValueError, 'flags'):
            validate(self.record)

    def test_wrong_output_digest(self):
        row = self.record['records'][0]
        row['stdout'] = 'false\n' + row['stdout'][5:]
        row['stdout_sha256'] = digest(row['stdout'])
        with self.assertRaisesRegex(ValueError, 'oracle'):
            validate(self.record)

    def test_changed_source(self):
        self.record['records'][0]['source_sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'source'):
            validate(self.record)

    def test_refusal_has_outline(self):
        row = next(r for r in self.record['records']
                   if r['case'] == 'sqrt-refusal' and r['mode'] == 'parallel-all')
        row['llvm_ir'] += '\ndefine void @ax.parallel.k.trial() {}\n'
        row['ir_sha256'] = digest(row['llvm_ir'])
        with self.assertRaisesRegex(ValueError, 'dispatch'):
            validate(self.record)

    def test_missing_callback_dispatch(self):
        row = next(r for r in self.record['records'] if r['dispatch'])
        row['llvm_ir'] = row['llvm_ir'].replace('@ax_team_run(', '@unused_team_run(')
        row['ir_sha256'] = digest(row['llvm_ir'])
        with self.assertRaisesRegex(ValueError, 'dispatch'):
            validate(self.record)

    def test_wrong_reference_fingerprint(self):
        self.record['reference_sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'provenance'):
            validate(self.record)

    def test_missing_release_log(self):
        with self.assertRaisesRegex(ValueError, 'release'):
            validate(self.record, '')


if __name__ == '__main__':
    unittest.main()
