"""Reject changed evidence of the source byte-range usability fix."""
import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'scripts'))
from playground_coordinates_evidence import validate


class CoordinateBrowserEvidence(unittest.TestCase):
    def setUp(self):
        folder = ROOT/'metrics/verification'
        self.red, self.green = [json.loads((folder/f'coordinate-browser-{name}.json').read_text())
                                for name in ('red', 'green')]
        self.red_log, self.green_log = [(folder/f'coordinate-browser-{name}.log').read_text()
                                        for name in ('red', 'green')]

    def check(self):
        return validate(self.red, self.green, self.red_log, self.green_log)

    def test_complete(self):
        self.assertEqual(self.check(), (6, 11, 6))

    def test_wrong_eof_selection(self):
        self.green['observations'][0]['clicks'][0]['selection']['start'] -= 1
        with self.assertRaisesRegex(ValueError, 'coordinate browser'):
            self.check()

    def test_wrong_continuation_range(self):
        self.green['observations'][-1]['clicks'][-1]['position'] = 'Line 2, column 10'
        with self.assertRaisesRegex(ValueError, 'coordinate browser'):
            self.check()

    def test_no_actual_red(self):
        self.red['observations'] = copy.deepcopy(self.green['observations'])
        with self.assertRaisesRegex(ValueError, 'coordinate browser'):
            self.check()

    def test_missing_observation(self):
        self.green['observations'].pop()
        with self.assertRaisesRegex(ValueError, 'coordinate browser'):
            self.check()

    def test_changed_provenance(self):
        self.green['source_hashes']['playground/app.js'] = '0'*64
        with self.assertRaisesRegex(ValueError, 'coordinate browser'):
            self.check()

    def test_changed_repair(self):
        self.green['repaired_output'] += '; modified\n'
        with self.assertRaisesRegex(ValueError, 'coordinate browser'):
            self.check()

    def test_wrong_exit_record(self):
        self.red_log = self.green_log
        with self.assertRaisesRegex(ValueError, 'coordinate browser'):
            self.check()


if __name__ == '__main__':
    unittest.main()
