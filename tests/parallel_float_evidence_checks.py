"""Reject incomplete or altered worker binary64 observations during report replay."""
import gzip
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from parallel_float_evidence import validate
from parallel_float_edges import digest


class ParallelFloatEvidence(unittest.TestCase):
    def setUp(self):
        archive = ROOT / 'metrics/verification/parallel-float-edges.json.gz'
        self.record = json.loads(gzip.decompress(archive.read_bytes()))

    def test_complete(self):
        self.assertEqual(validate(self.record), (14, 112, 32))

    def test_missing_observation(self):
        self.record['records'].pop()
        with self.assertRaisesRegex(ValueError, 'incomplete observations'):
            validate(self.record)

    def test_duplicate_observation(self):
        self.record['records'][-1] = self.record['records'][0]
        with self.assertRaisesRegex(ValueError, 'repeated mode'):
            validate(self.record)

    def test_wrong_stdout_even_with_matching_hash(self):
        row = self.record['records'][0]
        row['stdout'] = 'false\n' + row['stdout'][5:]
        row['stdout_sha256'] = digest(row['stdout'])
        with self.assertRaisesRegex(ValueError, 'native oracle mismatch'):
            validate(self.record)

    def test_callback_shape_even_with_matching_hash(self):
        row = next(r for r in self.record['records'] if r['dispatch'])
        row['llvm_ir'] = row['llvm_ir'].replace('@ax.parallel.k.', '@wrong.callback.')
        row['ir_sha256'] = digest(row['llvm_ir'])
        with self.assertRaisesRegex(ValueError, 'callback shape mismatch'):
            validate(self.record)

    def test_callback_not_dispatched(self):
        row = next(r for r in self.record['records'] if r['dispatch'])
        row['llvm_ir'] = row['llvm_ir'].replace('@ax_team_run(', '@unused_team_run(')
        row['ir_sha256'] = digest(row['llvm_ir'])
        with self.assertRaisesRegex(ValueError, 'callback shape mismatch'):
            validate(self.record)

    def test_mislabeled_schedule(self):
        row = next(r for r in self.record['records']
                   if r['mode'] == 'graph-32-slp-unroll-late')
        row['flags'] = [flag for flag in row['flags'] if flag != '--ir-slp']
        with self.assertRaisesRegex(ValueError, 'incorrect route flags'):
            validate(self.record)

    def test_reference_fingerprint(self):
        self.record['reference_sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'reference does not match'):
            validate(self.record)

    def test_generator_fingerprint(self):
        self.record['generator_sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'generator changed'):
            validate(self.record)

    def test_missing_release_proof(self):
        with self.assertRaisesRegex(ValueError, 'missing release oracle'):
            validate(self.record, '')


if __name__ == '__main__':
    unittest.main()
