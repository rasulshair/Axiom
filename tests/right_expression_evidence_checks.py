"""Exercise the live release evidence gate for grouped right operands."""
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from right_expression_evidence import validate

ROOT = Path(__file__).resolve().parents[1]


class RightExpressionEvidence(unittest.TestCase):
    def setUp(self):
        self.detail = (ROOT/'metrics/verification/release-detail.log').read_text()
        self.lines = [line for line in self.detail.splitlines() if line.startswith('{"source": "rhs-')]

    def test_complete(self):
        self.assertEqual(validate(self.detail), (4, 40))

    def test_missing_mode(self):
        self.assertTrue(self.lines)
        with self.assertRaisesRegex(ValueError, 'right operand'):
            validate(self.detail.replace(self.lines[0] + '\n', '', 1))

    def test_duplicate_mode(self):
        self.assertTrue(self.lines)
        with self.assertRaisesRegex(ValueError, 'right operand'):
            validate(self.detail + '\n' + self.lines[0] + '\n')

    def test_wrong_output(self):
        row = json.loads(self.lines[0])
        row['stdout'] = 'incorrect\n'
        with self.assertRaisesRegex(ValueError, 'right operand'):
            validate(self.detail.replace(self.lines[0], json.dumps(row), 1))

    def test_wrong_trap_location(self):
        line = next(line for line in self.lines if '"source": "rhs-trap"' in line)
        row = json.loads(line)
        row['stderr'] = 'axiom:1:1: invalid i64 division\n'
        with self.assertRaisesRegex(ValueError, 'right operand'):
            validate(self.detail.replace(line, json.dumps(row), 1))

    def test_wrong_source(self):
        row = json.loads(self.lines[0])
        row['sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'right operand'):
            validate(self.detail.replace(self.lines[0], json.dumps(row), 1))


if __name__ == '__main__':
    unittest.main()
