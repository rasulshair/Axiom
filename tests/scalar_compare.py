"""Shared reference runner for scalar source programs with exact expected results."""
import hashlib
from itertools import count
import json
import subprocess

from ir_constants import ROUTES
from ir_native import observe


def compare_programs(compiler, cases, reference, work, after=None, record=False):
    routes = [(name, compiler, flags) for name, flags in ROUTES]
    if reference:
        routes.insert(0, ('reference', reference, []))
    serial = count()
    for name, text, expected in cases:
        path = work / (name + '.ax')
        path.write_text(text)
        for level in ('-O0', '-O3'):
            for route, exe, flags in routes:
                binary = work / f'program-{next(serial)}'
                subprocess.run([exe, path, level, *flags, '-o', binary], check=True, timeout=30)
                outcome = observe(binary)
                if outcome != expected:
                    raise AssertionError((name, level, route, expected, outcome))
                if reference or record:
                    print(json.dumps(dict(source=name, sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                                          level=level, route=route, status=outcome[0],
                                          stdout=outcome[1], stderr=outcome[2])))
        if after is not None:
            after(compiler, name, path)
