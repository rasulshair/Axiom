"""Audit campaign accounting with copies of actual libFuzzer records."""
import gzip
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from collect_metrics import fuzz_campaigns


class Campaigns(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.folder = Path(work.name)
        for kind in ('lexer', 'parser', 'frontend'):
            for suffix in ('json', 'log.gz'):
                name = f'fuzz-{kind}.{suffix}'
                shutil.copyfile(ROOT / 'metrics' / name, self.folder / name)
        self.path = self.folder / 'fuzz-frontend.json'
        self.raw = gzip.decompress(self.path.with_suffix('.log.gz').read_bytes())
        self.run = json.loads(self.path.read_text())

    def test_legacy(self):
        self.assertEqual(len(fuzz_campaigns(self.folder)), 3)

    def test_recompressed_duplicate(self):
        other = self.folder / 'fuzz-frontend-copy.json'
        shutil.copyfile(self.path, other)
        other.with_suffix('.log.gz').write_bytes(gzip.compress(self.raw, mtime=123))
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            fuzz_campaigns(self.folder)

    def test_unfinished(self):
        log = self.raw.split(b'Done ')[0]
        self.path.with_suffix('.log.gz').write_bytes(gzip.compress(log))
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            fuzz_campaigns(self.folder)

    def test_wrong_count(self):
        self.run['executions'] += 1
        self.path.write_text(json.dumps(self.run))
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            fuzz_campaigns(self.folder)

    def test_wrong_seed(self):
        self.run['seed'] = -1
        self.path.write_text(json.dumps(self.run))
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            fuzz_campaigns(self.folder)

    def test_wrong_target(self):
        self.run['command'][0] = 'build/fuzz/fuzz_lexer'
        self.path.write_text(json.dumps(self.run))
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            fuzz_campaigns(self.folder)

    def test_failed_run(self):
        self.run['returncode'] = 1
        self.path.write_text(json.dumps(self.run))
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            fuzz_campaigns(self.folder)

    def test_mixed_runs(self):
        self.path.with_suffix('.log.gz').write_bytes(gzip.compress(self.raw + self.raw))
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            fuzz_campaigns(self.folder)


if __name__ == '__main__':
    unittest.main()
