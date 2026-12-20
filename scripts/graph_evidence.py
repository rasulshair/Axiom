"""Validate captured scalar results against the inputs used by native tests."""
import hashlib
import statistics
import tempfile
from pathlib import Path
from compare_dse import INPUTS
from ir_native import cases


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_scalar_paths(rows):
    fixture = Path('tests/lit/ir/native.ax')
    expected = {}
    with tempfile.TemporaryDirectory() as work:
        for source, answer in cases(fixture, Path(work)):
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            require(digest not in expected, f'duplicate scalar input {source.name}')
            expected[digest] = (source.name, answer)
    keys = {(digest, level, route) for digest in expected for level in ('-O0', '-O3')
            for route in ('reference', 'direct', 'graph', 'graph-dse')}
    seen = set()
    for row in rows:
        key = row['sha256'], row['level'], row['route']
        require(key in keys, f'unexpected scalar observation {key}')
        require(key not in seen, f'duplicate scalar observation {key}')
        seen.add(key)
        name, answer = expected[key[0]]
        require(name == row['source'], f'wrong scalar source for {key}')
        require(type(row['status']) is int and
                (row['status'], row['stdout'], row['stderr']) == answer, f'wrong scalar outcome for {key}')
    require(seen == keys, f'missing scalar observations for {len(keys - seen)} of {len(keys)} combinations')
    return len(expected)


def scalar_pass_table(record):
    sources = [f'tests/lit/ir/{name}.ax' for name in INPUTS]
    require(set(record['inputs']) == set(sources), 'unexpected pass measurement inventory')
    lines = ['|Input|Axiom instructions|LLVM O0|LLVM O2|O2 IR generation (µs)|',
             '|---|---:|---:|---:|---:|']
    for source in sources:
        entry = record['inputs'][source]
        require(hashlib.sha256(Path(source).read_bytes()).hexdigest() == entry['sha256'],
                f'changed source for {source}')
        modes = entry['modes']
        require(set(modes) == {'-O0', '-O2'}, f'wrong levels for {source}')
        by_hash = {}
        for pair in modes.values():
            require(set(pair) == {'off', 'on'}, f'missing pass setting for {source}')
            for setting, result in pair.items():
                graph = result['graph']
                require(graph == modes['-O0'][setting]['graph'], f'inconsistent graph for {source}')
                counts = (result['llvm_instructions'], result['llvm_stores'])
                require(0 <= graph['stores'] <= graph['instructions'] and 0 <= counts[1] <= counts[0],
                        f'invalid instruction counts for {source}')
                require(by_hash.setdefault(result['llvm_sha256'], counts) == counts,
                        f'inconsistent LLVM counts for {source}')
                samples = result['samples']
                require(len(samples) == 6 and all(
                    0 < s['irgen_ns'] < s['wall_ns'] and 0 < s['llvm_ns'] < s['wall_ns']
                    for s in samples), f'invalid phase timing for {source}')
        raw, opt = modes['-O0'], modes['-O2']
        fields = []
        for setting in ('off', 'on'):
            phase = opt[setting]['samples']
            median = statistics.median(s['irgen_ns'] for s in phase) / 1000
            fields.append([raw[setting]['graph']['instructions'], raw[setting]['llvm_instructions'],
                           opt[setting]['llvm_instructions'], f'{median:.1f}'])
        cells = '|'.join(f'{a} → {b}' for a, b in zip(*fields))
        lines.append(f'|[{Path(source).stem}](../{source})|{cells}|')
    return lines


def validate_constant_paths(rows):
    from ir_constants import cases as constant_cases, ROUTES, source_text
    expected = {}
    for name, body, answer, _ in constant_cases():
        digest = hashlib.sha256(source_text(body).encode()).hexdigest()
        require(digest not in expected, f'duplicate constant input {name}')
        expected[digest] = (name, answer)
    keys = {(digest, level, route) for digest in expected for level in ('-O0', '-O3')
            for route in ('reference', *(route for route, _ in ROUTES))}
    seen = set()
    for row in rows:
        key = row['sha256'], row['level'], row['route']
        require(key in keys and key not in seen, f'unexpected or duplicate constant observation {key}')
        seen.add(key)
        name, answer = expected[key[0]]
        require(name == row['source'], f'wrong constant source for {key}')
        require(type(row['status']) is int and
                (row['status'], row['stdout'], row['stderr']) == answer, f'wrong constant outcome for {key}')
    require(seen == keys, f'missing constant observations: {len(keys - seen)}')
    return len(expected)


def constant_pass_table(record):
    from compare_constants import INPUTS as CONSTANT_INPUTS, MODES
    sources = [f'tests/lit/ir/{name}.ax' for name in CONSTANT_INPUTS]
    require(set(record['inputs']) == set(sources), 'unexpected constant pass measurement inventory')
    lines = ['|Input|Pass|Graph loads|Graph stores|LLVM O0 instructions|LLVM O2 instructions|O2 IR generation (µs)|',
             '|---|---|---:|---:|---:|---:|---:|']
    for source in sources:
        entry = record['inputs'][source]
        require(hashlib.sha256(Path(source).read_bytes()).hexdigest() == entry['sha256'],
                f'changed constant source for {source}')
        modes = entry['modes']
        require(set(modes) == {'-O0', '-O2'}, f'wrong constant levels for {source}')
        graph_hashes, llvm_hashes = {}, {}
        for pair in modes.values():
            require(set(pair) == set(MODES), f'missing constant pass setting for {source}')
            for setting, item in pair.items():
                graph = item['graph']
                require(graph == modes['-O0'][setting]['graph'], f'inconsistent constant graph for {source}')
                counts = (graph['instructions'], graph['loads'], graph['stores'])
                require(0 <= counts[1] + counts[2] <= counts[0]
                        and min(counts[1:]) >= 0, f'invalid constant graph counts for {source}')
                require(graph_hashes.setdefault(graph['sha256'], counts) == counts,
                        f'inconsistent graph hash counts for {source}')
                counts = (item['llvm_instructions'], item['llvm_loads'], item['llvm_stores'])
                require(0 <= counts[1] + counts[2] <= counts[0] and min(counts[1:]) >= 0,
                        f'invalid constant LLVM counts for {source}')
                require(llvm_hashes.setdefault(item['llvm_sha256'], counts) == counts,
                        f'inconsistent constant LLVM counts for {source}')
                samples = item['samples']
                require(len(samples) == 6 and all(0 < s['irgen_ns'] < s['wall_ns']
                        and 0 < s['llvm_ns'] < s['wall_ns'] for s in samples),
                        f'invalid constant phase timing for {source}')
        raw, opt = modes['-O0'], modes['-O2']
        before, after = raw['off']['graph'], raw['cprop']['graph']
        require(before['instructions'] == after['instructions'] and before['stores'] == after['stores']
                and after['loads'] <= before['loads'], f'constant propagation changed graph shape for {source}')
        for setting in MODES:
            graph = raw[setting]['graph']
            median = statistics.median(s['irgen_ns'] for s in opt[setting]['samples']) / 1000
            lines.append(f'|[{Path(source).stem}](../{source})|{setting}|{graph["loads"]}|{graph["stores"]}|'
                         f'{raw[setting]["llvm_instructions"]}|{opt[setting]["llvm_instructions"]}|{median:.1f}|')
    return lines


def validate_program_paths(rows, cases, routes, kind):
    expected = {}
    for name, source, answer in cases:
        digest = hashlib.sha256(source.encode()).hexdigest()
        require(digest not in expected, f'duplicate {kind} input {name}')
        expected[digest] = (name, answer)
    keys = {(digest, level, route) for digest in expected for level in ('-O0', '-O3')
            for route in ('reference', *(route for route, _ in routes))}
    seen = set()
    for row in rows:
        key = row['sha256'], row['level'], row['route']
        require(key in keys and key not in seen, f'unexpected or duplicate {kind} observation {key}')
        seen.add(key)
        name, answer = expected[key[0]]
        require(row['source'] == name and type(row['status']) is int and
                (row['status'], row['stdout'], row['stderr']) == answer, f'wrong {kind} outcome for {key}')
    require(seen == keys, f'missing {kind} observations for {len(keys - seen)} of {len(keys)} combinations')
    return len(expected)


def validate_call_paths(rows):
    from ir_calls import cases, ROUTES
    return validate_program_paths(rows, cases(Path('tests/lit/ir/calls.ax')), ROUTES, 'call')


def validate_builtin_paths(rows):
    from ir_builtins import cases, ROUTES
    return validate_program_paths(rows, cases(Path('tests/lit/ir/numerics.ax')), ROUTES, 'builtin')


def constant_scale_table(record):
    from compare_constant_scale import SIZES, SAMPLES, MODES, source
    require(set(record['cases']) == {str(n) for n in SIZES}, 'unexpected scaling input inventory')
    fields = ['|Branches|Baseline cprop ms|Candidate cprop ms|No cprop ms|'
              'Baseline cprop KiB|Candidate cprop KiB|No cprop KiB|',
              '|---:|---:|---:|---:|---:|---:|---:|']
    require(set(record['binaries']) == {'baseline', 'candidate'} and
            all(len(v) == 64 and set(v) <= set('0123456789abcdef') for v in record['binaries'].values()),
            'invalid scaling compiler digests')
    for n in SIZES:
        case = record['cases'][str(n)]
        require(case['source_sha256'] == hashlib.sha256(source(n).encode()).hexdigest(),
                'changed scaling input')
        modes = case['modes']
        require(set(modes) == set(MODES), 'missing scaling modes')
        digests = {}
        times, memory = [], []
        for mode in MODES:
            samples = modes[mode]['samples']
            require(len(samples) == SAMPLES and all(
                type(s['wall_ns']) is int and s['wall_ns'] > 0 and
                type(s['max_rss_kib']) is int and s['max_rss_kib'] > 0 and
                len(s['dump_sha256']) == 64 and set(s['dump_sha256']) <= set('0123456789abcdef')
                for s in samples), 'invalid scaling samples')
            digests[mode] = {s['dump_sha256'] for s in samples}
            require(len(digests[mode]) == 1, 'inconsistent scaling graph')
            times.append(f"{statistics.median(s['wall_ns'] for s in samples)/1e6:.2f}")
            memory.append(f"{int(statistics.median(s['max_rss_kib'] for s in samples)):,}")
        require(digests['baseline'] == digests['candidate'] != digests['raw'],
                'changed optimized scaling graph')
        fields.append('|' + '|'.join([str(n), *times, *memory]) + '|')
    return fields

def validate_procedure_paths(rows):
    from ir_procedures import cases, ROUTES
    return validate_program_paths(rows, cases(Path('tests/lit/ir/procedures.ax')), ROUTES, 'procedure')

def validate_array_paths(rows):
    from ir_arrays import cases
    from scalar_compare import ROUTES
    return validate_program_paths(rows, cases(Path('tests/lit/ir/array_kernel.ax')), ROUTES, 'array')

def validate_alias_paths(rows):
    from ir_aliases import cases, ROUTES
    return validate_program_paths(rows, cases(Path('tests/lit/ir/array_alias.ax')), ROUTES, 'alias')
