"""Check full serial array initialization-proof composition at the O2 SLP boundary."""
import argparse
from datetime import datetime, timezone
import gzip
import json
from pathlib import Path
import re
import tempfile

from ir_array_rse_composed import (ACCEPTED, FLAGS, GRAPH, SOURCES as O3_SOURCES,
                                  checked, digest, file_hash, graph_proof, inputs, run)

ROOT = Path(__file__).resolve().parents[1]
SOURCES = (*O3_SOURCES, 'tests/ir_array_rse_composed_o2.py')
ROUTES = {
    'accepted': ['-O2'],
    'direct': ['-O2'],
    'without_rse': ['-O2', *FLAGS],
    'with_rse': ['-O2', *FLAGS, '--ir-array-rse'],
}
REJECTIONS = {
    'lower_optimization': (['-O1', *FLAGS, '--ir-array-rse'],
                           '--ir-slp requires native compilation with --via-ir and -O2 or -O3'),
    'parallel_workers': ([*ROUTES['with_rse'], '--parallel-workers=2'],
                         '--ir-array-rse cannot be combined with --parallel-workers'),
}
SENTINEL = b'preserve existing output\n'


def require(condition, message):
    if not condition:
        raise ValueError(message)


def check_sites(graph):
    """Graph IDs renumber when a store disappears; locations and dimensions must not."""
    function = block = None
    sites = []
    for line in graph.splitlines():
        if line.startswith('fn '):
            function = line.split()[1]
            block = 'bb0:'  # single-block functions omit the label
        elif re.fullmatch(r'bb[0-9]+:', line):
            block = line
        elif 'check_index ' in line:
            match = re.search(r'check_index dim=([0-9]+) .* (@[0-9]+:[0-9]+)$', line)
            require(function is not None and block is not None and match, 'malformed index check')
            sites.append((function, block, *match.groups()))
    return sites


def proof(before, after, removed):
    return (graph_proof(before, after, removed) and check_sites(before) == check_sites(after))


def check_rejections(compiler, folder):
    source = folder / 'boundary.ax'
    source.write_text('fn main()->i64 { return 0; }\n')
    destination = folder / 'existing output'
    destination.write_bytes(SENTINEL)
    rows = []
    for name, (flags, diagnostic) in REJECTIONS.items():
        result = run([compiler, source, *flags, '-o', destination])
        got = [result.returncode, result.stdout, result.stderr]
        require(got == [1, '', f'axc: {diagnostic}\n'], (name, got))
        require(destination.read_bytes() == SENTINEL, (name, 'destination overwritten'))
        rows.append(dict(name=name, flags=flags, result=got,
                         destination_sha256=file_hash(destination)))
    print('PASS composed O2 boundary rejections and existing output preservation', flush=True)
    return rows


def check(compiler, reference=None):
    rows = []
    with tempfile.TemporaryDirectory(prefix='axiom O2 proof ') as work:
        folder = Path(work)
        for name, (source, removed, expected) in inputs().items():
            src = folder / (name + '.ax')
            src.write_text(source)
            before = checked([compiler, src, *GRAPH])
            after = checked([compiler, src, *GRAPH, '--ir-array-rse'])
            require(proof(before, after, removed), (name, 'store/check inventory'))
            observations = []
            for route, flags in ROUTES.items():
                if route == 'accepted' and reference is None:
                    continue
                chosen = reference if route == 'accepted' else compiler
                exe = folder / 'native'
                require(not checked([chosen, src, *flags, '-o', exe]), (name, route, 'compiler stdout'))
                actual = run([exe])
                got = (actual.returncode, actual.stdout, actual.stderr)
                require(got == expected, (name, route, got, expected))
                obs = dict(route=route, flags=flags, result=got, binary_sha256=file_hash(exe))
                exe.unlink()
                if route in ('without_rse', 'with_rse'):
                    raw = checked([compiler, src, *flags, '--emit-llvm'])
                    require(re.search(r'^define .*@main\(', raw, re.M) and '@ax_team_run(' not in raw,
                            (name, route, 'malformed LLVM or unexpected dispatch'))
                    obs.update(raw_ir=raw, ir_sha256=digest(raw))
                observations.append(obs)
            rows.append(dict(name=name, source_sha256=digest(source), removed=removed,
                             before=before, after=after, before_sha256=digest(before),
                             after_sha256=digest(after), observations=observations))
            print('PASS', name, 'O2 composed proof, preserved checks and exact native outputs', flush=True)
        rejections = check_rejections(compiler, folder)
    return rows, rejections


def record(compiler, reference, provenance, output):
    p = json.loads(provenance.read_text())
    require(p['reference_revision'] == ACCEPTED, 'reference revision')
    require(p['candidate_tree'] == p['build_candidate_tree'], 'built candidate tree')
    for role, binary in (('candidate', compiler), ('reference', reference)):
        revision = p[role + '_revision']
        require(checked(['git', '-C', ROOT, 'rev-parse', revision + '^{tree}']).strip() == p[role + '_tree'],
                (role, 'source tree'))
        require(file_hash(binary) == p[role + '_sha256'], (role, 'compiler identity'))
        require(file_hash(binary.parent / 'libaxiom_rt.a') == p[role + '_runtime_sha256'],
                (role, 'runtime identity'))
    require(checked(['git', '-C', ROOT, 'diff', '--exit-code', p['candidate_revision'],
                     '--', 'src', 'include', 'runtime']) == '', 'candidate source drift')
    rows, rejections = check(compiler, reference)
    data = dict(schema=1, utc=datetime.now(timezone.utc).isoformat(), provenance=p,
                provenance_sha256=file_hash(provenance),
                compiler_version=checked([compiler, '--version']).strip(),
                reference_version=checked([reference, '--version']).strip(),
                sources={name:file_hash(ROOT / name) for name in SOURCES}, rows=rows,
                rejections=rejections)
    with output.open('xb') as out:
        out.write(gzip.compress((json.dumps(data, separators=(',', ':')) + '\n').encode(), mtime=0))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('compiler', type=Path)
    parser.add_argument('--reference', type=Path)
    parser.add_argument('--record', type=Path)
    parser.add_argument('--provenance', type=Path)
    args = parser.parse_args()
    compiler = args.compiler.resolve()
    reference = args.reference.resolve() if args.reference else None
    if args.record:
        if not reference or not args.provenance or args.record.exists():
            parser.error('--record requires the installed reference, provenance and a new output path')
        record(compiler, reference, args.provenance.resolve(), args.record.resolve())
    else:
        if args.provenance:
            parser.error('--provenance requires --record')
        check(compiler, reference)
