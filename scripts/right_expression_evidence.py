"""Validate exact live outcomes for long grouped right operands."""
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tests'))
from ir_constants import ROUTES
from right_expressions import cases


def validate(detail):
    programs = list(cases())
    expected = []
    for name, source, (status, stdout, stderr) in programs:
        digest = hashlib.sha256(source.encode()).hexdigest()
        for level in ('-O0', '-O3'):
            for route, _ in ROUTES:
                expected.append(dict(source=name, sha256=digest, level=level,
                                     route=route, status=status, stdout=stdout, stderr=stderr))
    observed = [json.loads(line) for line in detail.splitlines()
                if line.startswith('{"source": "rhs-')]
    if observed != expected:
        raise ValueError('right operand evidence: missing, duplicate or incorrect live result')
    return len(programs), len(observed)
