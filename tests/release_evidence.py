"""Check release reporting against damaged copies of the saved build evidence."""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import collect_metrics as metrics


class Evidence(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        shutil.copytree(ROOT / 'metrics/verification', self.folder / 'verification')
        for name in ('analysis.json', 'coverage.json', 'ir.json'):
            shutil.copyfile(ROOT / 'metrics' / name, self.folder / name)
        self.matrix = self.folder / 'verification/matrix.json'
        self.data = json.loads(self.matrix.read_text())
        self.log = self.folder / 'verification/asan.log'

    def reject(self, reason):
        self.matrix.write_text(json.dumps(self.data))
        with patch.object(metrics, 'METRICS', self.folder), patch.object(
            metrics, 'defect_counts', side_effect=AssertionError('invalid record reached report generation')
        ):
            with self.assertRaisesRegex(ValueError, reason):
                metrics.report()

    def test_missing_commands(self):
        self.data['debug']['commands'].clear()
        self.reject('debug')

    def test_wrong_total(self):
        self.data['gccrelease']['ctest_count'] += 1
        self.reject('gccrelease')

    def test_inflated_checks(self):
        self.data['release']['checks'] += 1
        self.reject('release checks')

    def test_concatenated_logs(self):
        self.log.write_text(self.log.read_text() * 2)
        self.reject('asan')

    def test_sanitizer_diagnostic(self):
        self.log.write_text(self.log.read_text() + 'runtime error: signed integer overflow\n')
        self.reject('asan')

    def test_diagnostics_with_success_status(self):
        path = self.folder / 'analysis.json'
        quality = json.loads(path.read_text())
        quality['diagnostics'] = ['src/example.cpp:1:1: warning: diagnostic']
        path.write_text(json.dumps(quality))
        self.reject('static analysis')


if __name__ == '__main__':
    unittest.main()
