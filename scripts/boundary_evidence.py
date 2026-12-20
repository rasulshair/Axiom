"""Recompute the complete boundary experiment from archived raw observations."""
import math
import re
from pathlib import Path
import statistics

from boundary_bench import (ACCEPTED, CASES, CPP, MODES, PYTHON, ROUNDS, THREADS,
                            digest, expected, source)


def require(condition, detail):
    if not condition:
        raise ValueError('boundary benchmark: ' + detail)


def sha(value):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value) is not None


def observation(row, oracle, label):
    require(type(row.get('returncode')) is int and row['returncode'] == 0, label+' exit')
    require(row.get('stderr_sha256') == digest(b''), label+' stderr')
    require(row.get('output_sha256') == digest(oracle), label+' output')
    raw = row.get('kernel_seconds')
    try:
        value = float(raw)
    except (ValueError, TypeError):
        value = float('nan')
    require(isinstance(raw, str) and math.isfinite(value) and value > 0 and
            type(row.get('wall_ns')) is int and row['wall_ns'] > 0 and
            value <= row['wall_ns']/1e9, label+' timing')
    require(row.get('stdout_sha256') == digest(raw.encode('ascii')+b'\n'+oracle), label+' raw output')
    return value


def validate(record, root=Path('.')):
    require(record.get('schema') == 1 and record.get('accepted') == ACCEPTED and
            re.fullmatch('[0-9a-f]{40}', record.get('revision', '')), 'revision')
    require(isinstance(record.get('utc'), str) and record['utc'].endswith('+00:00'), 'timestamp')
    require(sha(record.get('compiler_sha256')) and sha(record.get('reference_sha256')), 'compiler hash')
    for field, path in (('cpp_sha256', CPP), ('python_sha256', PYTHON),
                        ('runner_sha256', 'bench/boundary_bench.py')):
        require(record.get(field) == digest((root/path).read_bytes()), field+' source')
    host = record.get('host', {})
    require(all(isinstance(host.get(key), str) and host[key] for key in
                ('cpu', 'os', 'python', 'numpy', 'clang')) and
            isinstance(host.get('simd'), list) and type(host.get('core')) is int and
            host['core'] >= 0 and host.get('threads') == THREADS, 'host')
    require(record.get('modes') == MODES and list(record['modes']) == list(MODES) and
            record.get('rounds') == ROUNDS and record.get('warmups') == 1, 'flags and rounds')
    cases = record.get('cases', [])
    require([(r.get('n'), r.get('repeats')) for r in cases] == list(CASES), 'case inventory')
    result = []
    for ordinal, case in enumerate(cases):
        n, repeats = CASES[ordinal]
        label = f'n={n}'
        oracle = expected(n, repeats)
        require(case.get('source_sha256') == digest(source(n, repeats).encode()), label+' source')
        require(case.get('expected_sha256') == digest(oracle), label+' oracle')
        binaries = case.get('binaries', {})
        require(set(binaries) == set(MODES)-{'python','numpy'} and
                all(sha(x) for x in binaries.values()), label+' binary hashes')
        reference = case.get('reference', {})
        require(sha(reference.get('binary_sha256')), label+' reference hash')
        observation(reference, oracle, label+' reference')
        modes = list(MODES)
        inventory = []
        for round_id in range(-1, ROUNDS):
            offset = (ordinal + round_id + 1) % len(modes)
            inventory.extend((round_id, i, mode) for i, mode in enumerate(modes[offset:]+modes[:offset]))
        samples = case.get('samples', [])
        require([(s.get('round'), s.get('position'), s.get('mode')) for s in samples] == inventory,
                label+' sample inventory')
        timings = {mode: [] for mode in MODES}
        walls = {mode: [] for mode in MODES}
        for sample in samples:
            value = observation(sample, oracle, label)
            if sample['round'] >= 0:
                timings[sample['mode']].append(value*1e6)
                walls[sample['mode']].append(sample['wall_ns']/1e6)
        result.append(dict(n=n, repeats=repeats,
                           times={mode: dict(median=statistics.median(values),
                                             low=min(values), high=max(values),
                                             process_ms=statistics.median(walls[mode]))
                                  for mode, values in timings.items()}))
    return result
