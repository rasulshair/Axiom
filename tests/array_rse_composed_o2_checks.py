"""Reject damaged O2 proofs, route comparisons and option-boundary evidence."""
import gzip
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from array_rse_composed_o2_evidence import ARCHIVE, digest, validate


class O2ComposedRSEEvidence(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(gzip.decompress((ROOT / 'metrics/verification' / ARCHIVE).read_bytes()))

    def reject(self, message):
        with self.assertRaisesRegex(ValueError, message):
            validate(self.data, ROOT)

    def test_complete(self):
        self.assertEqual(validate(self.data, ROOT), (47, 188, 20, 2))

    def test_missing_live_rejections(self):
        detail = '\n'.join('PASS ' + row['name'] + ' O2 composed proof, preserved checks and exact native outputs'
                           for row in self.data['rows'])
        with self.assertRaisesRegex(ValueError, 'live O2 results'):
            validate(self.data, ROOT, detail)

    def test_wrong_optimization_level(self):
        self.data['rows'][0]['observations'][3]['flags'][0] = '-O3'
        self.reject('O2 route flags')

    def test_missing_rse_route(self):
        self.data['rows'][0]['observations'].pop()
        self.reject('route inventory')

    def test_wrong_exact_trap(self):
        row = next(row for row in self.data['rows'] if row['name'] == 'bounds')
        row['observations'][-1]['result'][2] = ''
        self.reject('native oracle')

    def test_missing_index_check(self):
        row = next(row for row in self.data['rows'] if 'check_index ' in row['after'])
        row['after'] = row['after'].replace('check_index ', 'unproven_check ', 1)
        row['after_sha256'] = digest(row['after'])
        self.reject('store/check inventory')

    def test_changed_index_site_without_changing_count(self):
        import re
        row = next(row for row in self.data['rows'] if 'check_index ' in row['after'])
        row['after'] = re.sub(r'(check_index .* )@[0-9]+:[0-9]+$', r'\g<1>@999:999',
                              row['after'], count=1, flags=re.M)
        row['after_sha256'] = digest(row['after'])
        self.reject('store/check inventory')

    def test_parallel_llvm(self):
        obs = self.data['rows'][0]['observations'][-1]
        obs['raw_ir'] += '\ncall void @ax_team_run()\n'
        obs['ir_sha256'] = digest(obs['raw_ir'])
        self.reject('LLVM fingerprint')

    def test_bad_rejection_result(self):
        self.data['rejections'][0]['result'][0] = 0
        self.reject('rejection contract')

    def test_modified_destination(self):
        self.data['rejections'][1]['destination_sha256'] = digest('overwritten')
        self.reject('rejection contract')

    def test_missing_rejection(self):
        self.data['rejections'].pop()
        self.reject('rejection inventory')

    def test_modified_source(self):
        self.data['sources']['tests/ir_array_rse_composed.py'] = '0' * 64
        self.reject('source provenance')

    def test_modified_install(self):
        self.data['provenance']['build_candidate_tree'] = '0' * 40
        self.reject('build provenance')


if __name__ == '__main__':
    unittest.main()
