"""Reject incorrect all-pass ThreadSanitizer and partial setup evidence."""
import gzip
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from parallel_composed_race_evidence import validate
from verify_parallel_schedule import digest


class ParallelComposedRaceEvidence(unittest.TestCase):
    def setUp(self):
        self.record = json.loads(gzip.decompress(
            (ROOT/'metrics/verification/parallel-composed-race.json.gz').read_bytes()))

    def test_complete(self):
        self.assertEqual(validate(self.record), (7, 14))

    def test_missing_shape(self):
        self.record['cases'].pop()
        with self.assertRaisesRegex(ValueError, 'case inventory'):
            validate(self.record)

    def test_missing_fallback(self):
        self.record['cases'][0]['runs'].pop()
        with self.assertRaisesRegex(ValueError, 'run inventory'):
            validate(self.record)

    def test_changed_pass(self):
        self.record['flags'].remove('--ir-cprop')
        with self.assertRaisesRegex(ValueError, 'protocol'):
            validate(self.record)

    def test_changed_reference(self):
        row = self.record['cases'][0]['reference']
        row['stdout'] = 'false\n' + row['stdout'][5:]
        row['stdout_sha256'] = digest(row['stdout'])
        with self.assertRaisesRegex(ValueError, 'oracle'):
            validate(self.record)

    def test_wrong_worker_lifecycle(self):
        row = self.record['cases'][0]
        row['runs'][1]['stderr'] = row['runs'][0]['stderr']
        with self.assertRaisesRegex(ValueError, 'lifecycle'):
            validate(self.record)

    def test_missing_real_tsan_reads(self):
        row = self.record['cases'][0]
        row['instrumented_ir'] = row['instrumented_ir'].replace('__tsan_read','__not_read')
        row['instrumented_ir_sha256'] = digest(row['instrumented_ir'])
        with self.assertRaisesRegex(ValueError, 'not TSan-instrumented'):
            validate(self.record)

    def test_wrong_reference_hash(self):
        self.record['reference_sha256'] = '0'*64
        with self.assertRaisesRegex(ValueError, 'provenance'):
            validate(self.record)

    def test_sanitizer_failure(self):
        self.record['cases'][0]['runs'][0]['returncode'] = 66
        with self.assertRaisesRegex(ValueError, 'native oracle'):
            validate(self.record)


if __name__ == '__main__':
    unittest.main()
