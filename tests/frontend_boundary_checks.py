"""Validate the actual focused frontend fuzz archive and reject corrupt evidence."""
from copy import deepcopy
import gzip
import hashlib
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from frontend_boundary_evidence import validate


class FrontendBoundaryEvidence(unittest.TestCase):
    def setUp(self):
        self.folder = ROOT / 'metrics' / 'verification'
        self.record = json.loads((self.folder / 'frontend-boundary-corpus-replay.json').read_text())
        path = ROOT / 'metrics' / ('fuzz-' + self.record['campaign'] + '.json')
        self.campaign = json.loads(path.read_text())
        self.raw = gzip.decompress(path.with_suffix('.log.gz').read_bytes())
        self.archive = (self.folder / 'frontend-boundary-corpus.tar.gz').read_bytes()
        self.replay = gzip.decompress((self.folder / 'frontend-boundary-corpus-replay.log.gz').read_bytes())

    def check(self):
        return validate(self.campaign, self.record, self.raw, self.archive, self.replay, ROOT)

    def test_complete(self):
        self.assertEqual(self.check(), (self.campaign['executions'],
                                       self.record['corpus_files'], self.record['replay_executions']))

    def test_seed_bytes(self):
        self.record['preflight']['seed_sources']['tests/fuzz/corpus/float-out-of-range.ax'] += '\n'
        with self.assertRaisesRegex(ValueError, 'seed bytes'):
            self.check()

    def test_seed_inventory(self):
        self.record['preflight']['seed_sha256'].pop('tests/fuzz/corpus/float-out-of-range.ax')
        with self.assertRaisesRegex(ValueError, 'seed inventory'):
            self.check()

    def test_wrong_revision(self):
        self.record['preflight']['revision'] = 'a' * 40
        with self.assertRaisesRegex(ValueError, 'pre-run provenance'):
            self.check()

    def test_campaign_count(self):
        self.campaign['executions'] += 1
        with self.assertRaisesRegex(ValueError, 'raw campaign completion'):
            self.check()

    def test_corpus_identity(self):
        self.archive += b'x'
        with self.assertRaisesRegex(ValueError, 'replay identity'):
            self.check()

    def test_corpus_count(self):
        self.campaign['corpus_files'] += 1
        with self.assertRaisesRegex(ValueError, 'corpus inventory'):
            self.check()

    def test_replay_totals(self):
        self.record['included_in_campaign_totals'] = True
        with self.assertRaisesRegex(ValueError, 'replay identity'):
            self.check()

    def test_replay_binary(self):
        self.record['replay_binary_sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'replay identity'):
            self.check()

    def test_replay_mixed_logs(self):
        self.replay += self.replay
        self.record['replay_log_sha256'] = hashlib.sha256(self.replay).hexdigest()
        with self.assertRaisesRegex(ValueError, 'replay completion'):
            self.check()

    def test_sanitizer_configuration(self):
        self.campaign['asan'] = 'halt_on_error=0'
        with self.assertRaisesRegex(ValueError, 'campaign outcome'):
            self.check()


if __name__ == '__main__':
    unittest.main()
