"""Validate native vector-tail observations and the preserved AVX2 hot kernel."""
import hashlib
import re
from pathlib import Path

from ir_simd import EXTENTS, MODES, REFERENCE, expected, source_text, validate_codegen


def simd_results(rows):
    if not rows:
        raise ValueError('missing SIMD evidence header')
    header = rows[0]
    if (header['kind'] != 'header' or header['schema'] != 1 or
        not re.fullmatch(r'[0-9a-f]{64}', header['compiler_sha256']) or
        not re.fullmatch(r'[0-9a-f]{64}', header['reference_sha256']) or
        not header['compiler_version'] or not header['reference_version']):
        raise ValueError('invalid SIMD evidence header')
    template = Path('tests/lit/ir/simd_tails.ax').read_text()
    modes = {**REFERENCE, **MODES}
    expected_keys = [(n, route) for n in EXTENTS for route in modes]
    seen = []
    codegen = []
    for row in rows[1:]:
        n, route = row['extent'], row['route']
        if (type(n) is not int or n not in EXTENTS or route not in modes or
            row['flags'] != modes[route] or row['source_sha256'] !=
            hashlib.sha256(source_text(template, n).encode()).hexdigest()):
            raise ValueError('invalid SIMD evidence source or flags')
        if row['kind'] == 'native':
            key = n, route
            if key in seen or key not in expected_keys:
                raise ValueError('unexpected or duplicate SIMD native observation')
            actual = [float(value) for value in row['stdout'].splitlines()]
            if type(row['status']) is not int or row['status'] != 0 or row['stderr'] or actual != expected(n):
                raise ValueError('wrong SIMD output or status')
            seen.append(key)
        elif row['kind'] == 'codegen':
            if (n, route) != (65, 'graph-avx2-unchecked') or codegen:
                raise ValueError('unexpected or duplicate SIMD codegen observation')
            for name, field in [('scale', 'scale'), ('shift', 'shift'), ('ordered_sum', 'reduction')]:
                if '@ax.' + name + '(' not in row[field].splitlines()[0]:
                    raise ValueError('wrong preserved SIMD function')
            if not row['assembly'].startswith('ax.scale:') or not re.search(
                    r'(?m)^\s*\.size\s+ax\.scale,', row['assembly']):
                raise ValueError('missing preserved SIMD assembly')
            validate_codegen(row['scale'], row['shift'], row['reduction'], row['remarks'], row['assembly'])
            codegen.append(row)
        else:
            raise ValueError('unknown SIMD evidence kind')
    if seen != expected_keys or len(codegen) != 1:
        raise ValueError('missing or reordered SIMD observations')
    return len(EXTENTS), len(seen)
