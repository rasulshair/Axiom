"""The composed-schedule race archive must fail closed on incomplete evidence."""
import copy
import gzip
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from parallel_schedule_evidence import validate
from verify_parallel_schedule import digest


class ParallelScheduleEvidence(unittest.TestCase):
    def setUp(self):
        path = ROOT / 'metrics/verification/parallel-schedule-race.json.gz'
        self.record = json.loads(gzip.decompress(path.read_bytes()))

    def test_complete(self):
        self.assertEqual(validate(self.record), (2, 4))

    def test_missing_fallback(self):
        self.record['cases'][0]['runs'].pop()
        with self.assertRaisesRegex(ValueError, 'run inventory'):
            validate(self.record)

    def test_duplicate_case(self):
        self.record['cases'][1] = copy.deepcopy(self.record['cases'][0])
        with self.assertRaisesRegex(ValueError, 'case inventory'):
            validate(self.record)

    def test_wrong_stdout_with_matching_digest(self):
        run = self.record['cases'][0]['runs'][0]
        run['stdout'] = run['stdout'].replace('true', 'false', 1)
        run['stdout_sha256'] = digest(run['stdout'])
        with self.assertRaisesRegex(ValueError, 'native oracle'):
            validate(self.record)

    def test_changed_direct_baseline(self):
        ref = self.record['cases'][0]['reference']
        ref['stdout'] = ref['stdout'].replace('true', 'false', 1)
        ref['stdout_sha256'] = digest(ref['stdout'])
        with self.assertRaisesRegex(ValueError, 'direct baseline oracle'):
            validate(self.record)

    def test_fallback_not_observed(self):
        row = self.record['cases'][0]
        row['runs'][1]['stderr'] = row['runs'][0]['stderr']
        with self.assertRaisesRegex(ValueError, 'worker lifecycle'):
            validate(self.record)

    def test_sanitizer_error(self):
        self.record['cases'][0]['runs'][0]['returncode'] = 66
        with self.assertRaisesRegex(ValueError, 'native oracle'):
            validate(self.record)

    def test_uninstrumented_callback_even_with_matching_hash(self):
        row = self.record['cases'][0]
        row['instrumented_ir'] = row['instrumented_ir'].replace('__tsan_read', '__absent_read')
        row['instrumented_ir_sha256'] = digest(row['instrumented_ir'])
        with self.assertRaisesRegex(ValueError, 'not TSan-instrumented'):
            validate(self.record)

    def test_mislabeled_schedule(self):
        self.record['flags'].remove('--ir-slp')
        with self.assertRaisesRegex(ValueError, 'protocol'):
            validate(self.record)

    def test_bad_source_hash(self):
        self.record['source_hashes']['tests/parallel_schedule_fallback.c'] = '0'*64
        with self.assertRaisesRegex(ValueError, 'source fingerprint'):
            validate(self.record)


if __name__ == '__main__':
    unittest.main()
