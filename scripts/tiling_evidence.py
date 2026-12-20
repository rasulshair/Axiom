"""Validate the source-level tile experiment and regenerate the paired table."""
import hashlib
import json
import math
from pathlib import Path
import statistics

from compare_tiling import CASES, CPP_FLAGS, MODES, SAMPLES, generate, output_digest
from graph_runtime_evidence import require, sha


def ordinary_digest(n):
    # Independent exact model for the small-integer timed inputs. The product
    # repeats every lcm(7,5) k values. Cache the 35 residue pairs rather than
    # reexecuting a cubic workload when regenerating a report.
    q, r = divmod(n, 35)
    lookup = {}
    for a in range(7):
        for b in range(5):
            terms = [((a+k) % 7)*((b+k*n) % 5) for k in range(35)]
            lookup[a, b] = q*sum(terms)+sum(terms[:r])
    return output_digest([lookup[i*n % 7, j % 5] for i in range(n) for j in range(n)])


def read_tiling_rows(folder):
    expected = {'header.json', *(f'{n}-{tile}.jsonl' for n, tile in CASES)}
    require({p.name for p in folder.iterdir()} == expected, 'wrong tiling record inventory')
    raw = (folder/'header.json').read_bytes()
    for n, tile in CASES:
        raw += (folder/f'{n}-{tile}.jsonl').read_bytes()
    return [json.loads(line) for line in raw.splitlines()]


def tiling_table(rows):
    require(rows and rows[0].get('kind') == 'header', 'missing tiling header')
    h = rows[0]
    require(h['schema'] == 1 and h['flags'] == MODES and h['oracle_flags'] == CPP_FLAGS
            and h['cases'] == [list(c) for c in CASES] and h['samples'] == SAMPLES,
            'wrong tiling protocol')
    require(len(h['revision']) == 40 and all(c in '0123456789abcdef' for c in h['revision'])
            and sha(h['compiler_sha256']) and h['compiler_version'] and h['cxx_version']
            and h['generator_sha256'] == hashlib.sha256(Path('bench/compare_tiling.py').read_bytes()).hexdigest()
            and h['oracle_sha256'] == hashlib.sha256(Path('bench/cpp/matmul_oracle.cpp').read_bytes()).hexdigest(),
            'wrong tiling compiler/source provenance')
    require(type(h['host']['core']) is int and h['host']['core'] >= 0 and h['host']['cpu']
            and h['host']['flags'] and h['host']['os'] and h['host']['ram'] and h['utc'],
            'missing tiling host')
    modes = [(route, tiled) for route in MODES for tiled in (False, True)]
    require(len(rows) == 1+len(CASES)*(1+len(modes)*(SAMPLES+1)), 'incomplete or extra tiling records')
    index, times, oracle = 1, {}, None
    for n, tile in CASES:
        case = rows[index]
        index += 1
        expected = ordinary_digest(n)
        require(case['kind'] == 'case' and (case['n'], case['tile']) == (n, tile)
                and case['elements'] == n*n and case['output_sha256'] == expected
                and sha(case['oracle_binary_sha256']), 'wrong tiling C++ oracle output')
        if oracle is None:
            oracle = case['oracle_binary_sha256']
        require(oracle == case['oracle_binary_sha256'], 'changed tiling oracle binary')
        binaries = {}
        sources = {t: hashlib.sha256(generate(n, tile, 'ordinary', t).encode()).hexdigest()
                   for t in (False, True)}
        for round_no in range(-1, SAMPLES):
            rotation = max(round_no, 0)
            for position, (route, tiled) in enumerate(modes[rotation:]+modes[:rotation]):
                record = rows[index]
                index += 1
                require(record['kind'] == 'sample' and (record['n'], record['tile']) == (n, tile)
                        and record['round'] == round_no and record['position'] == position
                        and record['route'] == route and record['tiled'] is tiled,
                        'missing, duplicated or reordered tiling sample')
                require(record['source_sha256'] == sources[tiled] and sha(record['binary_sha256'])
                        and record['output_sha256'] == expected, 'wrong tiling source, binary or output')
                key = route, tiled
                binaries.setdefault(key, record['binary_sha256'])
                require(binaries[key] == record['binary_sha256'], 'changed tiling binary')
                elapsed, wall = record['kernel_seconds'], record['wall_ns']
                require(type(elapsed) in (int, float) and math.isfinite(elapsed) and type(wall) is int
                        and 0 < elapsed <= wall/1e9, 'invalid tiling timing')
                if round_no >= 0:
                    times.setdefault((n, tile, route, tiled), []).append(elapsed*1000)
    lines = ['|Extent|Tile|Route|Untiled kernel ms (median; min–max)|Tiled kernel ms (median; min–max)|Tiled / untiled|',
             '|---:|---:|---|---:|---:|---:|']
    for n, tile in CASES:
        for route in MODES:
            a, b = (times[n, tile, route, t] for t in (False, True))
            ma, mb = statistics.median(a), statistics.median(b)
            lines.append(f'|{n}|{tile}|{route}|{ma:.4f}; {min(a):.4f}–{max(a):.4f}|'
                         f'{mb:.4f}; {min(b):.4f}–{max(b):.4f}|{mb/ma:.3f}×|')
    return h, lines


def validate_tiling_correctness(record, raw, header):
    from ir_tiling import CASES as TEST_CASES, oracle

    require(record['schema'] == 1 and record['revision'] == header['revision']
            and record['compiler_sha256'] == header['compiler_sha256']
            and record['reference_revision'] == 'd0daefdde1502682b19a494c4e697a227745a6b8'
            and sha(record['reference_sha256']) and sha(record['oracle_binary_sha256'])
            and record['oracle_flags'] == ['-std=c++20', '-O3', '-ffp-contract=off']
            and record['generator_sha256'] == header['generator_sha256']
            and record['oracle_source_sha256'] == header['oracle_sha256']
            and record['test_sha256'] == hashlib.sha256(Path('tests/ir_tiling.py').read_bytes()).hexdigest()
            and record['log_sha256'] == hashlib.sha256(raw).hexdigest(), 'wrong tiling correctness provenance')
    expected = []
    routes = ['direct-o0', 'graph-o0', *MODES, 'reference-o0']
    for n, tile in TEST_CASES:
        for pattern in ('ordinary', 'cancellation'):
            output = output_digest(oracle(n, pattern))
            for tiled in (False, True):
                source = hashlib.sha256(generate(n, tile, pattern, tiled).encode()).hexdigest()
                for route in routes:
                    expected.append(f'PASS tiling {n=} {tile=} {pattern=} {tiled=} {route=} input={source} output={output}')
    observations = len(expected)
    expected += ['PASS tiling oracle rejects ordinary mutation', 'PASS tiling oracle rejects cancellation mutation']
    require(raw.decode().splitlines() == expected, 'wrong tiling correctness outcomes')
    return observations
