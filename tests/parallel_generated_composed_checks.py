"""Reject incomplete or mislabeled composed generated native observations."""
import gzip
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from parallel_generated_composed_evidence import validate
from parallel_generated import digest


class ParallelGeneratedComposedEvidence(unittest.TestCase):
    def setUp(self):
        self.record = json.loads(gzip.decompress(
            (ROOT/'metrics/verification/parallel-generated-composed.json.gz').read_bytes()))

    def row(self, kind, n, mode):
        return next(r for r in self.record['records']
                    if (r['kind'], r['n'], r['mode']) == (kind, n, mode))

    def reject(self, message):
        with self.assertRaisesRegex(ValueError, message):
            validate(self.record)

    def test_complete(self):
        self.assertEqual(validate(self.record), (56, 224, 20, 24))

    def test_missing_observation(self):
        self.record['records'].pop()
        self.reject('inventory')

    def test_reordered_observations(self):
        rows = self.record['records']
        rows[0], rows[1] = rows[1], rows[0]
        self.reject('inventory')

    def test_source_identity(self):
        self.row('dynamic', 33, 'parallel-all')['source_sha256'] = '0'*64
        self.reject('source')

    def test_wrong_pass(self):
        self.row('map', 8193, 'parallel-all')['flags'].remove('--ir-dse')
        self.reject('flags')

    def test_wrong_exit(self):
        self.row('trap', 33, 'parallel-all')['status'] = 0
        self.reject('oracle')

    def test_lost_stdout_prefix(self):
        row = self.row('trap', 1, 'parallel-all')
        row.update(stdout='', stdout_sha256=digest(''))
        self.reject('oracle')

    def test_wrong_trap_coordinate(self):
        row = self.row('trap', 33, 'parallel-all')
        row['stderr'] = row['stderr'].replace('axiom:1:', 'axiom:2:')
        row['stderr_sha256'] = digest(row['stderr'])
        self.reject('oracle')

    def test_large_tail_wrong_result_even_with_correct_digest(self):
        row = self.row('map', 8193, 'parallel-all')
        row['stdout'] += '99\n'
        row['stdout_sha256'] = digest(row['stdout'])
        self.reject('oracle')

    def test_alias_refusal_ir(self):
        row = self.row('shift', 33, 'parallel-all')
        row['llvm_ir'] = self.row('map', 33, 'parallel-all')['llvm_ir']
        row['ir_sha256'] = digest(row['llvm_ir'])
        self.reject('dispatch')

    def test_missing_parallel_outline(self):
        row = self.row('overwrite', 33, 'parallel-all')
        row['llvm_ir'] = 'define void @main() { ret void }'
        row['ir_sha256'] = digest(row['llvm_ir'])
        self.reject('dispatch')

    def test_stale_runtime(self):
        self.record['runtime_sha256'] = '0'*64
        self.reject('provenance')

    def test_wrong_reference_revision(self):
        self.record['reference_revision'] = self.record['compiler_revision']
        self.reject('provenance')

    def test_wrong_executable_digest(self):
        self.row('map', 33, 'parallel-all')['executable_sha256'] = 'wrong'
        self.reject('fingerprint')

    def test_missing_release_detail(self):
        with self.assertRaisesRegex(ValueError, 'release'):
            validate(self.record, '')


if __name__ == '__main__':
    unittest.main()
