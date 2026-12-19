"""Validate complete rotated graph runtime rounds before producing a table."""
import hashlib
import math
import re
import statistics
from pathlib import Path

from compare_graph_runtime import MODES, SAMPLES
from run_bench import specialized_source
from trials import SIZES


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(value):
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def validate_samples(rows, modes, samples):
    expected = {}
    order_modes = list(modes)
    for kernel, sizes in SIZES.items():
        for n in sizes:
            input_hash = hashlib.sha256(specialized_source(kernel, n).encode()).hexdigest()
            for round_no in range(-1, samples):
                rotation = max(round_no, 0)
                for position, mode in enumerate(order_modes[rotation:] + order_modes[:rotation]):
                    expected[kernel, n, mode, round_no] = (input_hash, position)
    seen = {}
    binaries = {}
    checksum = {}
    times = {}
    for row in rows[1:]:
        key = row['kernel'], row['n'], row['mode'], row['round']
        require(row['kind'] == 'sample' and type(row['n']) is int and type(row['round']) is int
                and type(row['position']) is int and key in expected and key not in seen,
                f'unknown or duplicate graph runtime sample {key}')
        require((row['input_sha256'], row['position']) == expected[key], f'wrong graph runtime source/order {key}')
        group = key[:3]
        binary = row['binary_sha256']
        require(sha(binary) and binaries.setdefault(group, binary) == binary,
                f'changed graph runtime executable {key}')
        def finite(x):
            return type(x) in (int, float) and math.isfinite(x)
        result, seconds, wall = row['checksum'], row['kernel_seconds'], row['wall_ns']
        require(finite(result) and checksum.setdefault(group, result) == result,
                f'changed graph runtime checksum {key}')
        require(finite(seconds) and type(wall) is int and 0 < seconds <= wall / 1e9,
                f'invalid graph runtime timing {key}')
        if row['round'] >= 0:
            times.setdefault(group, []).append(seconds)
        seen[key] = row
    require(seen.keys() == expected.keys(), 'missing graph runtime samples')
    require(list(seen) == list(expected), 'graph runtime samples out of recorded order')
    require(len({v for k, v in binaries.items() if k[2] == 'cpp'}) == 1, 'changed C++ executable')
    for kernel, sizes in SIZES.items():
        for n in sizes:
            ref = checksum[kernel, n, 'cpp']
            require(all(math.isclose(checksum[kernel, n, mode], ref, rel_tol=1e-9) for mode in modes),
                    f'graph runtime checksum differs from C++: {kernel}, {n}')
    return times


def graph_runtime_table(rows):
    require(rows and rows[0].get('kind') == 'header', 'missing graph runtime header')
    header = rows[0]
    require(header['schema'] == 1 and header['flags'] == MODES and header['samples'] == SAMPLES
            and sha(header['compiler_sha256'])
            and re.fullmatch(r'[0-9a-f]{40}', header['revision'])
            and header['cpp_source_sha256'] == hashlib.sha256(Path('bench/cpp/reference.cpp').read_bytes()).hexdigest(),
            'wrong graph runtime provenance')
    require(type(header['host']['core']) is int and header['host']['core'] >= 0
            and header['host']['cpu'] and header['host']['flags'] and header['host']['os']
            and header['compiler_version'] and header['cxx_version'], 'missing graph runtime host')
    times = validate_samples(rows, MODES, SAMPLES)
    lines = ['|Kernel|Extent|C++ ms|Direct checked ms|Graph checked / direct|Both passes checked / direct|'
             'Direct unchecked ms|Graph unchecked / direct|Both passes unchecked / direct|',
             '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for kernel, sizes in SIZES.items():
        for n in sizes:
            ms = {mode: statistics.median(times[kernel, n, mode])*1000 for mode in MODES}
            lines.append(f'|{kernel}|{n:,}|{ms["cpp"]:.4f}|{ms["direct_checked"]:.4f}|'
                         f'{ms["graph_checked"]/ms["direct_checked"]:.3f}×|'
                         f'{ms["graph_both_checked"]/ms["direct_checked"]:.3f}×|'
                         f'{ms["direct_unchecked"]:.4f}|'
                         f'{ms["graph_unchecked"]/ms["direct_unchecked"]:.3f}×|'
                         f'{ms["graph_both_unchecked"]/ms["direct_unchecked"]:.3f}×|')
    return header, lines
