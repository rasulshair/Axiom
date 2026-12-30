"""Reject incomplete or mislabeled generated callback race evidence."""
import gzip
import json
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from parallel_multi_dispatch_race_evidence import validate
from verify_parallel_multi_dispatch_race import digest


class ParallelMultiDispatchRaceEvidence(unittest.TestCase):
    def setUp(self):
        self.record = json.loads(gzip.decompress(
            (ROOT/'metrics/verification/parallel-multi-dispatch-race.json.gz').read_bytes()))

    def reject(self, message):
        with self.assertRaisesRegex(ValueError, message):
            validate(self.record)

    def test_complete(self):
        self.assertEqual(validate(self.record), (7, 14))

    def test_missing_shape(self):
        self.record['cases'].pop()
        self.reject('inventory')

    def test_wrong_protocol(self):
        self.record['flags'].remove('--ir-dse')
        self.reject('protocol')

    def test_stale_source(self):
        self.record['source_hashes']['runtime/axiom_parallel.c'] = '0'*64
        self.reject('source fingerprint')

    def test_reference_oracle(self):
        row = self.record['cases'][0]['reference']
        row.update(stdout='0\n', stdout_sha256=digest('0\n'))
        self.reject('reference oracle')

    def test_wrong_source_identity(self):
        self.record['cases'][0]['source_sha256'] = '0'*64
        self.reject('case fingerprint')

    def test_missing_instrumentation(self):
        row = self.record['cases'][0]
        # Real callback definition remains but its memory access calls are no longer
        # instrumented. Updating the digest must not defeat semantic validation.
        row['instrumented_ir'] = row['instrumented_ir'].replace('@__tsan_read', '@not_a_read')
        row['instrumented_ir_sha256'] = digest(row['instrumented_ir'])
        self.reject('not TSan-instrumented')

    def test_second_callback_not_instrumented(self):
        row = self.record['cases'][0]
        pattern = r'(^define [^\n]*@ax\.parallel\.second\.[^\n]*\n)(.*?)(^})'
        row['instrumented_ir'], count = re.subn(
            pattern, lambda m: m[1] + m[2].replace('@__tsan_write', '@not_a_write') + m[3],
            row['instrumented_ir'], flags=re.M | re.S)
        self.assertEqual(count, 1)
        row['instrumented_ir_sha256'] = digest(row['instrumented_ir'])
        self.reject('second: callback memory access was not TSan-instrumented')

    def test_injected_failure_not_observed(self):
        row = self.record['cases'][0]
        row['runs'][1]['stderr'] = row['runs'][0]['stderr']
        self.reject('worker lifecycle')

    def test_fallback_wrong_tail(self):
        run = self.record['cases'][-1]['runs'][1]
        run['stdout'] += '99\n'
        run['stdout_sha256'] = digest(run['stdout'])
        self.reject('native oracle')

    def test_wrong_dispatch_count(self):
        run = self.record['cases'][0]['runs'][0]
        run['stderr'] = run['stderr'].replace('runs=3', 'runs=2')
        self.reject('dynamic dispatch')

    def test_wrong_callback_order(self):
        run = self.record['cases'][0]['runs'][0]
        run['stderr'] = run['stderr'].replace('first_again=1', 'first_again=0')
        self.reject('dynamic dispatch')

    def test_team_not_reused(self):
        run = self.record['cases'][0]['runs'][0]
        run['stderr'] = run['stderr'].replace('stable_team=1', 'stable_team=0')
        self.reject('dynamic dispatch')

    def test_missing_null_fallback(self):
        run = self.record['cases'][0]['runs'][1]
        run['stderr'] = run['stderr'].replace('null_runs=3', 'null_runs=0')
        self.reject('dynamic dispatch')

    def test_missing_fallback(self):
        self.record['cases'][0]['runs'].pop()
        self.reject('run inventory')

    def test_stale_runtime(self):
        self.record['runtime_sha256'] = '0'*64
        self.reject('provenance')


if __name__ == '__main__':
    unittest.main()
