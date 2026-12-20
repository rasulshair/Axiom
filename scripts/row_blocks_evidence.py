"""Audit row/k-block timing, LLVM remarks and hot-kernel assembly."""
import hashlib
import json
import math
from pathlib import Path
import re
import statistics

from compare_tiling import CPP_FLAGS, output_digest
from graph_runtime_evidence import require, sha
from row_blocks import CASES, ROUTES, SAMPLES, VARIANTS, row_source
from tiling_evidence import ordinary_digest


def public_records(raw):
    """Project full raw compiler output to auditable textual arithmetic traces."""
    rows = [json.loads(line) for line in raw.splitlines()]
    for row in rows:
        if row['kind'] != 'codegen':
            continue
        ir, asm = row.pop('ir'), row.pop('assembly')
        require(row['ir_sha256'] == hashlib.sha256(ir.encode()).hexdigest()
                and row['asm_sha256'] == hashlib.sha256(asm.encode()).hexdigest(), 'changed raw hot kernel')
        row['ir_header'] = ir.splitlines()[0]
        row['assembly_header'] = asm.splitlines()[0]
        row['assembly_end'] = asm.splitlines()[-1].strip()
        row['arithmetic_trace'] = ' '.join(re.findall(r'(?m)^\s*(v(?:add|mul)(?:pd|sd))\s', asm))
        row['arithmetic_trace_sha256'] = hashlib.sha256(row['arithmetic_trace'].encode()).hexdigest()
        row['remarks_sha256'] = hashlib.sha256(row['remarks'].encode()).hexdigest()
    rows[0]['raw_sha256'] = hashlib.sha256(raw).hexdigest()
    return rows


def read_row_blocks(folder):
    expected = {'header.json', *(f'{n}-{tile}.jsonl' for n, tile in CASES)}
    require({p.name for p in folder.iterdir()} == expected, 'wrong row-block record inventory')
    raw = (folder/'header.json').read_bytes()
    for n, tile in CASES:
        raw += (folder/f'{n}-{tile}.jsonl').read_bytes()
    return [json.loads(line) for line in raw.splitlines()]


def codegen_counts(row):
    header, remarks = row['ir_header'], row['remarks']
    require(header.startswith('define ') and '@ax.kernel(' in header and header.endswith('{')
            and row['assembly_header'] == 'ax.kernel:' and re.match(r'^\.size\s+ax\.kernel,', row['assembly_end']),
            'missing row-block hot kernel')
    trace = row['arithmetic_trace']
    require(sha(row['ir_sha256']) and sha(row['asm_sha256']) and
            row['arithmetic_trace_sha256'] == hashlib.sha256(trace.encode()).hexdigest()
            and row['remarks_sha256'] == hashlib.sha256(remarks.encode()).hexdigest()
            and all(op in ('vaddpd', 'vmulpd', 'vaddsd', 'vmulsd') for op in trace.split()),
            'changed row-block arithmetic trace')
    widths = re.findall(r'loop-vectorize ax\.kernel Vectorized: .*?width: (\d+)', remarks)
    packed = sum(op.endswith('pd') for op in trace.split())
    scalar = sum(op.endswith('sd') for op in trace.split())
    missed_fp = 'loop-vectorize ax.kernel CantReorderFPOps:' in remarks
    return ','.join(sorted(set(widths), key=int)) or '—', packed, scalar, 'yes' if missed_fp else 'no'


def row_blocks_tables(rows):
    require(rows and rows[0].get('kind') == 'header', 'missing row-block header')
    h = rows[0]
    require(h['schema'] == 1 and h['flags'] == ROUTES and h['oracle_flags'] == CPP_FLAGS
            and h['variants'] == list(VARIANTS) and h['cases'] == [list(c) for c in CASES]
            and h['samples'] == SAMPLES, 'wrong row-block protocol')
    require(re.fullmatch(r'[0-9a-f]{40}', h['revision']) and sha(h['compiler_sha256'])
            and h['compiler_version'] and h['cxx_version'] and h['utc'] and sha(h['raw_sha256'])
            and h['generator_sha256'] == hashlib.sha256(Path('bench/row_blocks.py').read_bytes()).hexdigest()
            and h['base_generator_sha256'] == hashlib.sha256(Path('bench/compare_tiling.py').read_bytes()).hexdigest()
            and h['oracle_sha256'] == hashlib.sha256(Path('bench/cpp/matmul_oracle.cpp').read_bytes()).hexdigest(),
            'wrong row-block provenance')
    require(type(h['host']['core']) is int and h['host']['core'] >= 0 and h['host']['cpu']
            and h['host']['flags'] and h['host']['os'] and h['host']['ram'], 'missing row-block host')
    modes = [(route, variant) for route in ROUTES for variant in VARIANTS]
    require(len(rows) == 1+len(CASES)*(1+len(modes)*(SAMPLES+2)), 'incomplete row-block records')
    times, counts, index, oracle = {}, {}, 1, None
    for n, tile in CASES:
        case = rows[index]
        index += 1
        expected = ordinary_digest(n)
        require(case['kind'] == 'case' and (case['n'], case['tile']) == (n, tile)
                and case['elements'] == n*n and case['output_sha256'] == expected
                and sha(case['oracle_binary_sha256']), 'wrong row-block oracle output')
        if oracle is None:
            oracle = case['oracle_binary_sha256']
        require(oracle == case['oracle_binary_sha256'], 'changed row-block oracle binary')
        source_hashes = {v: hashlib.sha256(row_source(n, tile, 'ordinary', v).encode()).hexdigest() for v in VARIANTS}
        for variant in VARIANTS:
            for route in ROUTES:
                r = rows[index]
                index += 1
                require(r['kind'] == 'codegen' and (r['n'], r['tile'], r['route'], r['variant']) == (n, tile, route, variant)
                        and r['source_sha256'] == source_hashes[variant], 'wrong row-block codegen identity')
                counts[n, tile, route, variant] = codegen_counts(r)
        binaries = {}
        for round_no in range(-1, SAMPLES):
            rotation = max(round_no, 0)
            for position, (route, variant) in enumerate(modes[rotation:]+modes[:rotation]):
                r = rows[index]
                index += 1
                require(r['kind'] == 'sample' and (r['n'], r['tile'], r['route'], r['variant']) == (n, tile, route, variant)
                        and r['round'] == round_no and r['position'] == position, 'missing or reordered row-block sample')
                require(r['source_sha256'] == source_hashes[variant] and sha(r['binary_sha256'])
                        and r['output_sha256'] == expected, 'wrong row-block source, binary or output')
                key = route, variant
                binaries.setdefault(key, r['binary_sha256'])
                require(binaries[key] == r['binary_sha256'], 'changed row-block binary')
                elapsed, wall = r['kernel_seconds'], r['wall_ns']
                require(type(elapsed) in (float, int) and math.isfinite(elapsed) and type(wall) is int
                        and 0 < elapsed <= wall/1e9, 'invalid row-block timing')
                if round_no >= 0:
                    times.setdefault((n, tile, route, variant), []).append(elapsed*1000)
    timing = ['|Extent|Tile|Route|Untiled ms|3-axis / untiled|Row/k / untiled|Row/k ms (min–max)|',
              '|---:|---:|---|---:|---:|---:|---:|']
    code = ['|Extent|Tile|Route|Variant|LLVM vector widths|Packed add/mul|Scalar add/mul|FP reorder remark|',
            '|---:|---:|---|---|---:|---:|---:|---|']
    for n, tile in CASES:
        for route in ROUTES:
            a, b, c = (times[n, tile, route, v] for v in VARIANTS)
            ma, mb, mc = map(statistics.median, (a, b, c))
            timing.append(f'|{n}|{tile}|{route}|{ma:.4f}|{mb/ma:.3f}×|{mc/ma:.3f}×|{mc:.4f} ({min(c):.4f}–{max(c):.4f})|')
            for v in VARIANTS:
                w, packed, scalar, remark = counts[n, tile, route, v]
                code.append(f'|{n}|{tile}|{route}|{v}|{w}|{packed}|{scalar}|{remark}|')
    return h, timing, code


def validate_row_blocks_correctness(record, raw, header):
    from ir_tiling import CASES as TEST_CASES, oracle, MODES
    require(record['schema'] == 1 and record['revision'] == header['revision']
            and record['compiler_sha256'] == header['compiler_sha256']
            and record['reference_revision'] == 'd0daefdde1502682b19a494c4e697a227745a6b8'
            and sha(record['reference_sha256']) and sha(record['oracle_binary_sha256'])
            and record['generator_sha256'] == header['generator_sha256']
            and record['oracle_source_sha256'] == header['oracle_sha256']
            and record['test_sha256'] == hashlib.sha256(Path('tests/ir_row_blocks.py').read_bytes()).hexdigest()
            and record['log_sha256'] == hashlib.sha256(raw).hexdigest(), 'wrong row-block correctness provenance')
    expected = []
    for n, tile in TEST_CASES:
        for pattern in ('ordinary', 'cancellation'):
            output = output_digest(oracle(n, pattern))
            source = hashlib.sha256(row_source(n, tile, pattern, 'row-k').encode()).hexdigest()
            for route in ['direct-o0', 'graph-o0', *MODES, 'reference-o0']:
                expected.append(f'PASS row-k {n=} {tile=} {pattern=} {route=} input={source} output={output}')
    require(raw.decode().splitlines() == expected, 'wrong row-block correctness outcomes')
    return len(expected)
