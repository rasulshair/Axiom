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
