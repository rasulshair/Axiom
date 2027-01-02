#!/usr/bin/env python3
"""Regenerate results from real tool output. Stop on missing or inconsistent evidence."""
import collections
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import re
import statistics
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT)
sys.path.insert(0, str(ROOT / 'bench'))
from run_bench import validated_rows
sys.path.insert(0, str(ROOT / 'scripts'))
sys.path.insert(0, str(ROOT / 'tests'))
from graph_runtime_evidence import graph_runtime_table
from alias_evidence import alias_runtime_table, alias_codegen_table
from array_evidence import validate_array_replay
from simd_evidence import simd_results
from tiling_evidence import read_tiling_rows, tiling_table, validate_tiling_correctness
from parallel_evidence import validate_parallel
from dispatch_evidence import dispatch_table, validate_dispatch_race
from compiled_parallel_evidence import compiled_parallel_table
from compiled_team_evidence import table as compiled_team_table
from codegen_race_evidence import validate_codegen_race
from record_playground import validate_playground
from playground_http_evidence import validate as validate_playground_http
from playground_clean_evidence import validate as validate_clean_playground
from playground_grouped_evidence import validate as validate_grouped_browser
from playground_coordinates_evidence import validate as validate_coordinate_browser
from playground_scroll_evidence import validate as validate_scroll_browser
from playground_layout_evidence import validate as validate_layout_browser
from playground_download_evidence import validate as validate_download_browser
from playground_variance_evidence import validate as validate_variance_viewer
from launcher_path_evidence import validate as validate_launcher_path
from native_mode_evidence import validate as validate_native_mode
from literal_path_evidence import validate as validate_literal_path
from float_edges_evidence import validate as validate_float_edges
from range_bounds_evidence import validate as validate_range_bounds
from heap_boundaries_evidence import validate as validate_heap_boundaries
from variance_example_evidence import validate as validate_variance_example
from long_expression_evidence import validate as validate_long_expressions
from frontend_boundary_evidence import validate as validate_frontend_boundary
from range_fuzz_evidence import validate as validate_range_fuzz
from native_link_evidence import (validate as validate_native_link,
                                  validate_binary as validate_native_link_binary)
from artifact_output_evidence import (validate as validate_named_artifacts,
                                      validate_replay as validate_artifact_replay)
from input_path_evidence import validate as validate_source_paths
from stdout_identity_evidence import validate as validate_stdout_identity
from object_stream_evidence import validate as validate_object_stream
from dump_output_evidence import validate as validate_dump_output
from parallel_generated_evidence import validate_parallel_generated
from parallel_float_evidence import validate as validate_parallel_float
from parallel_schedule_evidence import validate as validate_parallel_schedule
from parallel_composed_evidence import validate as validate_parallel_composed
from parallel_composed_race_evidence import validate as validate_parallel_composed_race
from parallel_generated_composed_evidence import validate as validate_generated_composed
from parallel_generated_race_evidence import validate as validate_generated_race
from parallel_multi_dispatch_evidence import validate as validate_multi_dispatch
from parallel_multi_dispatch_race_evidence import validate as validate_multi_dispatch_race
from parallel_o2_composed_evidence import validate as validate_parallel_o2
from parallel_o2_race_evidence import validate as validate_parallel_o2_race
from parallel_recursive_evidence import validate as validate_recursive
from parallel_inspection_evidence import validate as validate_inspection
from playground_parallel_evidence import validate as validate_parallel_viewer, validate_clean as validate_clean_parallel_viewer
from parallel_recursive_race_evidence import validate as validate_recursive_race
from boundary_evidence import validate as validate_boundary
from boundary_hyperfine_evidence import validate as validate_boundary_hyperfine
from unroll_evidence import validate as validate_unroll
from storage_evidence import validate as validate_storage
from slp_evidence import validate as validate_slp
from matvec_evidence import validate as validate_matvec
from dot_evidence import validate as validate_dot, validate_codegen as validate_dot_codegen
from stencil_evidence import validate as validate_stencil, validate_codegen as validate_stencil_codegen
from stencil_bench import HEIGHT as STENCIL_HEIGHT
from test_inventory import inventory as build_test_inventory
from matvec_fp_evidence import validate as validate_matvec_fp
from stencil_fp_evidence import validate as validate_stencil_fp
from saxpy_runtime_evidence import validate as validate_saxpy_runtime
from remarks_evidence import validate as validate_remarks
from saxpy_location_evidence import validate as validate_saxpy_locations
from saxpy_padding_evidence import validate as validate_saxpy_padding
from saxpy_store_evidence import validate as validate_saxpy_stores
from stencil_profitability_evidence import verify as verify_stencil_profitability
from stencil_profitability_proof import validate as validate_stencil_profitability_proof
from array_rse_evidence import validate_paths as validate_rse_paths, validate_shape as validate_rse_shape, validate_stencil_llvm
from array_rse_generated_evidence import validate as validate_generated_rse
from array_rse_composed_evidence import validate as validate_composed_rse
from array_rse_composed_o2_evidence import validate as validate_o2_composed_rse
from saxpy_rse_timing_evidence import validate as validate_rse_timing
from saxpy_rse_long_evidence import validate as validate_rse_long
from saxpy_checked_evidence import validate as validate_checked_saxpy, focus_loop as checked_saxpy_focus_loop
from saxpy_checked_archive import load as load_checked_saxpy
from row_blocks_evidence import read_row_blocks, row_blocks_tables, validate_row_blocks_correctness
from graph_evidence import (scalar_pass_table, validate_scalar_paths,
                            constant_pass_table, validate_constant_paths, validate_call_paths, constant_scale_table,
                            validate_builtin_paths, validate_procedure_paths, validate_array_paths,
                            validate_alias_paths)

METRICS = Path('metrics')


def read(name):
    return json.loads((METRICS / name).read_text())


def write(name, value):
    (METRICS / name).write_text(json.dumps(value, indent=2) + '\n')


def require(condition, message):
    if not condition:
        raise ValueError(message)


def enum(header, name):
    source = Path('include/axiom', header + '.hpp').read_text()
    body = re.search('enum class ' + name + r'[^{]*\{([^}]*)}', source)[1]
    return [item.strip() for item in body.split(',') if item.strip()]


def inventory():
    subprocess.run(['bash', 'scripts/loc.sh'], check=True)
    loc = collections.Counter()
    for language, data in read('loc.json').items():
        if language == 'Total':
            continue
        for entry in data['reports']:
            p = Path(entry['name'])
            component = p.parent.as_posix() if p.parts[0] == 'src' else p.parts[0]
            loc[component] += entry['stats']['code']
    # Tokei does not recognize .ax. Count nonblank lines after removing comments.
    ax = {folder: sum(bool(line.split('//')[0].strip())
                      for path in Path(folder).rglob('*.ax') for line in path.read_text().splitlines())
          for folder in ('tests', 'bench', 'examples')}
    # Count distinct constant prefixes, not every interpolation of a dynamic message.
    cpp = '\n'.join(f.read_text() for f in sorted(Path('src').rglob('*.cpp')))
    prefixes = sorted(set(re.findall(r'\b(?:error|fail)\([^;]*?"([^"]+)"', cpp)))
    data = dict(tokei=dict(sorted(loc.items())), axiom_lines=ax,
                source=sum(v for k, v in loc.items() if k.startswith('src/') or k == 'include'),
                ast=enum('ast', 'Tag'), tokens=enum('lexer', 'Kind'), diagnostic_prefixes=prefixes)
    write('inventory.json', data)
    return data


def defect_counts():
    from defect_evidence import inventory as defect_inventory
    counts = defect_inventory()
    write('bugs.json', counts)
    return counts


def fuzz_campaigns(folder=METRICS):
    samples = {}
    digests = set()
    required = ('lexer', 'parser', 'frontend')
    generated = {'logic': 128, 'flow': 16, 'execute': 16, 'array': 16, 'arrayrse': 8, 'parallel': 5}
    original = [folder / f'fuzz-{target}.json' for target in required]
    additional = sorted(set(folder.glob('fuzz-*.json')) - set(original))
    for path in original + additional:
        name = path.stem.removeprefix('fuzz-')
        target = name.split('-', 1)[0]
        run = json.loads(path.read_text())
        raw = gzip.decompress(path.with_suffix('.log.gz').read_bytes())
        digest = hashlib.sha256(raw).digest()
        require(digest not in digests, f'duplicate fuzz log for {name}')
        digests.add(digest)
        log = raw.decode(errors='replace')
        totals = re.findall(r'^stat::number_of_executed_units:\s*(\d+)$', log, re.M)
        done = re.findall(r'^Done (\d+) runs in \d+ second\(s\)$', log, re.M)
        seeds = re.findall(r'^INFO: Seed: (\d+)$', log, re.M)
        if target in generated:
            seed_count = {'array': 5, 'arrayrse': 10, 'parallel': 18}.get(target, 3)
            lengths = [flag for flag in run['command'] if flag.startswith('-max_len=')]
            require(lengths == [f'-max_len={generated[target]}']
                    and run['command'][1] == f'build/corpus-{name}'
                    and 'tests/fuzz/corpus' not in run['command']
                    and run.get('seed') is not None
                    and re.search(rf'^INFO:\s+{seed_count} files found in ' + re.escape(run['command'][1]) + r'$', log, re.M),
                    f'inconsistent generated inputs for {name}')
        require(target in (*required, *generated) and run['command'][0] == f'build/fuzz/fuzz_{target}'
                and len(seeds) == 1 and int(seeds[0]) == run.get('seed', int(seeds[0]))
                and done == totals == [str(run['executions'])] and run['executions'] > 0
                and run['returncode'] == 0 and 'ERROR:' not in log and 'runtime error:' not in log,
                f'incomplete or inconsistent {name} campaign')
        if target in ('array', 'arrayrse', 'parallel'):
            seed_count, max_bytes = {'array': (5, 16), 'arrayrse': (10, 8), 'parallel': (18, 5)}[target]
            require(run.get('compiler_revision') and re.fullmatch(r'[0-9a-f]{40}', run['compiler_revision'])
                    and re.fullmatch(r'[0-9a-f]{64}', run['binary_sha256'])
                    and len(run['seeds']) == seed_count and all(
                        re.fullmatch(r'(?:[0-9a-f]{2}){1,' + str(max_bytes) + '}', seed) for seed in run['seeds'].values())
                    and run['crash_artifacts'] == []
                    and all(re.fullmatch(r'[0-9a-f]{64}', digest) for digest in run['source_sha256'].values()),
                    f'inconsistent array provenance for {name}')
            if target == 'arrayrse':
                require(run['seeds'] == {
                        f'seed-{mode}': bytes([5,mode,1,4,2,3,120,mode%2]).hex()
                        for mode in range(10)}
                        and {'tests/fuzz/arrayrse.cpp', 'tests/fuzz/arrayrse_oracle.hpp',
                             'src/ir/array_rse.cpp', 'CMakeLists.txt'} <= run['source_sha256'].keys(),
                        f'inconsistent initialization proof provenance for {name}')
            if target == 'parallel':
                require(run['seeds'] == {f'seed-{mode}': bytes([5,mode,4,120,mode%2]).hex()
                                        for mode in range(18)}
                        and {'tests/fuzz/parallel.cpp', 'tests/fuzz/parallel_oracle.hpp',
                             'tests/fuzz/execute_oracle.hpp', 'src/ir/parallel.cpp', 'CMakeLists.txt',
                             'CMakePresets.json'} <= run['source_sha256'].keys()
                        and run['asan'] and 'halt_on_error=1' in run['asan']
                        and run['ubsan'] == 'halt_on_error=1:print_stacktrace=1',
                        f'inconsistent parallel proof provenance for {name}')
        samples[name] = run
    return samples


def validate_trials():
    rows = read('bench.json')
    require(rows == validated_rows(METRICS / 'trials'),
            'benchmark table differs from validated raw trials')
    return rows


def change(before, after):
    return 100 * (before - after) / before if before else 0


CHECK_GROUPS = ('unit', 'lit', 'negative', 'differential', 'graph_differential', 'examples', 'driver',
                'inventory', 'version', 'install_local', 'trials', 'campaigns', 'ir_constants')


def validate_builds(matrix, quality):
    """Check the raw CTest summaries before using the release counts for all builds."""
    modes = ('release', 'debug', 'gccrelease', 'gccdebug', 'asan')
    for mode in modes:
        require(mode in matrix, f'missing configuration {mode} in verification matrix')
    release = matrix['release']
    for mode in modes:
        result = matrix[mode]
        commands = result['commands']
        stages = [step['command'][:2] for step in commands]
        require(stages == [['cmake', '--preset'], ['cmake', '--build'], ['ctest', '--test-dir']]
                and all(step['returncode'] == 0 for step in commands),
                f'missing or failed commands for {mode}')
        log = (METRICS / 'verification' / f'{mode}.log').read_text()
        # CTest 3 includes the failed count. CTest 4 omits it for a clean run.
        totals = re.findall(r'^100% tests passed(?:, 0 tests failed)? out of (\d+)$', log, re.M)
        count = result['ctest_count']
        require(count == release['ctest_count'] and count > 0 and totals == [str(count)]
                and 'runtime error:' not in log and 'ERROR: AddressSanitizer' not in log,
                f'inconsistent or failed CTest log for {mode}')
    require(sum(release.get(key, 0) for key in CHECK_GROUPS) == release['checks'],
            'release checks do not match the group totals')
    require(quality['returncode'] == 0 and quality['translation_units'] > 0
            and not quality['diagnostics'], 'static analysis missing or reported diagnostics')


def report():
    matrix = read('verification/matrix.json')
    quality = read('analysis.json')
    validate_builds(matrix, quality)
    release = matrix['release']
    coverage_data = read('coverage.json')['data'][0]
    coverage = coverage_data['totals']
    proof_coverage = next(item['summary'] for item in coverage_data['files']
                          if item['filename'] == 'src/ir/parallel.cpp')
    ir = read('ir.json')
    observations = [json.loads(line) for line in
                    (METRICS / 'verification/scalar-paths.jsonl').read_text().splitlines()]
    programs = validate_scalar_paths(observations)
    scalar_table = scalar_pass_table(read('verification/dead-stores.json'))
    constants = [json.loads(line) for line in
                 (METRICS / 'verification/constant-paths.jsonl').read_text().splitlines()]
    constant_programs = validate_constant_paths(constants)
    constant_table = constant_pass_table(read('verification/constant-phases.json'))
    calls = [json.loads(line) for line in
             (METRICS / 'verification/call-paths.jsonl').read_text().splitlines()]
    call_programs = validate_call_paths(calls)
    scale_table = constant_scale_table(read('verification/constant-scale.json'))
    builtins = [json.loads(line) for line in
                (METRICS / 'verification/builtin-paths.jsonl').read_text().splitlines()]
    builtin_programs = validate_builtin_paths(builtins)
    procedures = [json.loads(line) for line in
                  (METRICS / 'verification/procedure-paths.jsonl').read_text().splitlines()]
    procedure_programs = validate_procedure_paths(procedures)
    arrays = [json.loads(line) for line in
              (METRICS / 'verification/array-paths.jsonl').read_text().splitlines()]
    array_programs = validate_array_paths(arrays)
    graph_runtime = [json.loads(line) for line in
                     gzip.decompress((METRICS / 'verification/graph-runtime.jsonl.gz').read_bytes()).splitlines()]
    graph_runtime_header, graph_runtime_rows = graph_runtime_table(graph_runtime)
    alias_paths = [json.loads(line) for line in
                   (METRICS / 'verification/alias-paths.jsonl').read_text().splitlines()]
    alias_programs = validate_alias_paths(alias_paths)
    alias_runtime = [json.loads(line) for line in
                     gzip.decompress((METRICS / 'verification/alias-runtime.jsonl.gz').read_bytes()).splitlines()]
    alias_header, alias_rows = alias_runtime_table(alias_runtime)
    alias_codegen = json.loads(gzip.decompress((METRICS / 'verification/alias-codegen.json.gz').read_bytes()))
    codegen_rows = alias_codegen_table(alias_codegen, alias_header)
    simd_rows = [json.loads(line) for line in
                 gzip.decompress((METRICS / 'verification/simd-paths.jsonl.gz').read_bytes()).splitlines()]
    simd_programs, simd_observations = simd_results(simd_rows)
    tiling_rows = read_tiling_rows(METRICS / 'verification/tiling-runtime')
    tiling_header, tiling_results = tiling_table(tiling_rows)
    tiling_observations = validate_tiling_correctness(
        read('verification/tiling-correctness.json'),
        (METRICS / 'verification/tiling-correctness.log').read_bytes(), tiling_header)
    row_header, row_timing, row_codegen = row_blocks_tables(read_row_blocks(METRICS / 'verification/row-blocks-runtime'))
    row_observations = validate_row_blocks_correctness(
        read('verification/row-blocks-correctness.json'),
        (METRICS / 'verification/row-blocks-correctness.log').read_bytes(), row_header)
    parallel = validate_parallel(read('verification/parallel-runtime.json'), METRICS / 'verification')
    dispatch_header, dispatch_results = dispatch_table(
        [json.loads(line) for line in (METRICS / 'verification/parallel-dispatch.jsonl').read_text().splitlines()])
    validate_dispatch_race(read('verification/parallel-dispatch-tsan.json'),
                          (METRICS / 'verification/parallel-dispatch-tsan.log').read_bytes())
    compiled_header, compiled_results = compiled_parallel_table(
        [json.loads(line) for line in (METRICS / 'verification/compiled-parallel.jsonl').read_text().splitlines()])
    team_header, team_binaries, team_observations, team_results = compiled_team_table(
        [json.loads(line) for line in (METRICS/'verification/compiled-team.jsonl').read_text().splitlines()],
        METRICS/'verification/compiled-team-raw.zip', ROOT)
    race_cases, race_elements = validate_codegen_race(METRICS / 'verification/compiled-parallel-race')
    playground = read('verification/playground-browser.json')
    validate_playground(playground,(METRICS/'verification/playground-browser.log').read_bytes())
    playground_unroll = read('verification/playground-unroll-browser.json')
    validate_playground(playground_unroll,(METRICS/'verification/playground-unroll-browser.log').read_bytes())
    playground_slp=read('verification/playground-slp-browser.json')
    validate_playground(playground_slp,(METRICS/'verification/playground-slp-browser.log').read_bytes())
    playground_remarks=read('verification/playground-remarks-browser.json')
    validate_playground(playground_remarks,(METRICS/'verification/playground-remarks-browser.log').read_bytes())
    validate_clean_playground(read('verification/playground-slp-clean-20270101-late-cleanup.json'), ROOT)
    grouped_browser=validate_grouped_browser(read('verification/playground-grouped-browser.json'),
                                             (METRICS/'verification/playground-grouped-browser.log').read_text())
    coordinates = validate_coordinate_browser(
        read('verification/coordinate-browser-red.json'), read('verification/coordinate-browser-green.json'),
        (METRICS/'verification/coordinate-browser-red.log').read_text(),
        (METRICS/'verification/coordinate-browser-green.log').read_text())
    scroll = validate_scroll_browser(
        read('verification/scroll-browser-red.json'), read('verification/scroll-browser-green.json'),
        (METRICS/'verification/scroll-browser-red.log').read_text(),
        (METRICS/'verification/scroll-browser-green.log').read_text())
    layout = validate_layout_browser(
        read('verification/layout-browser-red.json'), read('verification/layout-browser-green.json'),
        (METRICS/'verification/layout-browser-red.log').read_text(),
        (METRICS/'verification/layout-browser-green.log').read_text())
    download = validate_download_browser(
        read('verification/download-browser-red.json'), read('verification/download-browser-green.json'),
        (METRICS/'verification/download-browser-red.log').read_text(),
        (METRICS/'verification/download-browser-green.log').read_text())
    variance_viewer = validate_variance_viewer(
        read('verification/variance-viewer-red.json'), read('verification/variance-viewer-green.json'),
        (METRICS/'verification/variance-viewer-red.log').read_text(),
        (METRICS/'verification/variance-viewer-green.log').read_text())
    launcher_path = validate_launcher_path(
        read('verification/launcher-path-red.json'), read('verification/launcher-path-green.json'),
        (METRICS/'verification/launcher-path-red.log').read_text(),
        (METRICS/'verification/launcher-path-green.log').read_text(),
        (METRICS/'verification/release-detail.log').read_text(), ROOT)
    http_failures,http_cases=validate_playground_http(read('verification/playground-http-regression.json'),
        (METRICS/'verification/release-detail.log').read_text(), ROOT)
    native_link = read('verification/native-link-regression.json')
    validate_native_link(native_link, (METRICS/'verification/release-detail.log').read_text(), ROOT)
    validate_native_link_binary(read('verification/native-link-binary-replay.json'), native_link, ROOT)
    named_artifacts = read('verification/named-artifact-regression.json')
    artifact_observations = validate_named_artifacts(named_artifacts,
        (METRICS/'verification/release-detail.log').read_text(), ROOT)
    artifact_replays = validate_artifact_replay(read('verification/named-artifact-binary-replay.json'),
                                              named_artifacts, ROOT)
    source_paths = read('verification/input-path-regression.json')
    source_observations, source_pairs = validate_source_paths(source_paths,
        (METRICS/'verification/release-detail.log').read_text(), ROOT)
    require(source_paths['baseline_run']['binary_sha256'] == named_artifacts['candidate_run']['compiler_sha256'],
            'source path baseline does not match verified named artifact compiler')
    stdout_paths = read('verification/stdout-identity-regression.json')
    stream_probes, alias_probes, stream_errors = validate_stdout_identity(stdout_paths,
        (METRICS/'verification/release-detail.log').read_text(), ROOT)
    require(stdout_paths['baseline_run']['binary_sha256'] == source_paths['candidate_run']['binary_sha256'],
            'stdout identity baseline does not match verified source path compiler')
    object_stream = read('verification/object-stream-regression.json')
    good_streams, bad_streams, object_errors, linked_streams = validate_object_stream(object_stream,
        (METRICS/'verification/release-detail.log').read_text(), ROOT)
    require(object_stream['baseline_sha256'] == stdout_paths['candidate_run']['binary_sha256'],
            'object stream baseline does not match verified stdout identity compiler')
    dump_output = read('verification/dump-output-regression.json')
    dump_observations, false_dump_success, corrected_dumps = validate_dump_output(dump_output,
        (METRICS/'verification/release-detail.log').read_text(), ROOT)
    require(dump_output['baseline_sha256'] == object_stream['candidate_sha256'],
            'inspection baseline does not match verified object stream compiler')

    literal_path_failures, literal_path_cases = validate_literal_path(
        read('verification/literal-path-regression.json'),
        (METRICS/'verification/release-detail.log').read_text(), ROOT)
    native_mode_record = read('verification/native-mode-regression.json')
    native_mode_cases = validate_native_mode(native_mode_record,
        (METRICS/'verification/release-detail.log').read_text(), ROOT)
    native_mode_binary = read('verification/native-mode-binary-replay.json')
    validate_native_link_binary(native_mode_binary, native_mode_record, ROOT)

    long_programs, long_failures, long_rows = validate_long_expressions(
        read('verification/long-expressions.json'),
        (METRICS/'verification/release-detail.log').read_text())
    variance_cases, variance_rows = validate_variance_example(
        read('verification/variance-example.json'),
        (METRICS/'verification/release-detail.log').read_text(), ROOT)
    heap_cases, heap_native, heap_audits = validate_heap_boundaries(
        read('verification/heap-boundaries.json'),
        (METRICS/'verification/release-detail.log').read_text(), ROOT)
    float_edge_cases, float_edge_rows = validate_float_edges(read('verification/float-edges.json'),
        (METRICS/'verification/release-detail.log').read_text(), ROOT)

    range_cases, range_rows = validate_range_bounds(read('verification/range-bounds.json'),
        (METRICS/'verification/release-detail.log').read_text(), ROOT)

    generated_native = validate_parallel_generated(
        [json.loads(line) for line in (METRICS/'verification/parallel-generated.jsonl').read_text().splitlines()])
    parallel_float = validate_parallel_float(
        json.loads(gzip.decompress((METRICS/'verification/parallel-float-edges.json.gz').read_bytes())),
        (METRICS/'verification/release-detail.log').read_text(),ROOT)
    parallel_schedule = validate_parallel_schedule(
        json.loads(gzip.decompress((METRICS/'verification/parallel-schedule-race.json.gz').read_bytes())), ROOT)
    parallel_composed = validate_parallel_composed(
        json.loads(gzip.decompress((METRICS/'verification/parallel-composed.json.gz').read_bytes())),
        (METRICS/'verification/release-detail.log').read_text(), ROOT)
    parallel_composed_race = validate_parallel_composed_race(
        json.loads(gzip.decompress((METRICS/'verification/parallel-composed-race.json.gz').read_bytes())), ROOT)
    generated_composed = validate_generated_composed(
        json.loads(gzip.decompress((METRICS/'verification/parallel-generated-composed.json.gz').read_bytes())),
        (METRICS/'verification/release-detail.log').read_text(), ROOT)
    generated_race = validate_generated_race(
        json.loads(gzip.decompress((METRICS/'verification/parallel-generated-race.json.gz').read_bytes())), ROOT)
    multi_dispatch = validate_multi_dispatch(
        json.loads(gzip.decompress((METRICS/'verification/parallel-multi-dispatch.json.gz').read_bytes())),
        (METRICS/'verification/release-detail.log').read_text(), ROOT)
    multi_race = validate_multi_dispatch_race(
        json.loads(gzip.decompress((METRICS/'verification/parallel-multi-dispatch-race.json.gz').read_bytes())), ROOT)
    boundary = validate_boundary(read('verification/boundary-bench.json'), ROOT)
    boundary_ratios = [r['times']['direct-unchecked']['median']/r['times']['cpp']['median'] for r in boundary]
    full_boundary_record=read('verification/boundary-hyperfine.json')
    full_boundary=validate_boundary_hyperfine(full_boundary_record,ROOT)
    paired_boundary_record=read('verification/boundary-bench.json')
    for paired,full in zip(paired_boundary_record['cases'],full_boundary_record['cases']):
        require(paired['n']==full['n'] and paired['repeats']==full['repeats'] and
                paired['binaries']==full['binaries'],'boundary remeasurement changed an executable')
    full_boundary_ratios=[r['times']['direct-unchecked']['median']/r['times']['cpp']['median'] for r in full_boundary]

    matvec = validate_matvec(read('verification/matvec-bench.json'), ROOT)
    matvec_ratios = [r['times']['direct-row']['median']/r['times']['cpp-row']['median'] for r in matvec]
    dot_record = read('verification/dot-bench.json')
    dot = validate_dot(dot_record,ROOT)
    dot_codegen = validate_dot_codegen(read('verification/dot-codegen.json'),dot_record,ROOT)
    dot_ratios = [r['times']['direct-unchecked']['median']/r['times']['cpp']['median'] for r in dot]
    dot_binary_matches = sum(c['reference']['binary_sha256']==c['binaries']['direct-unchecked']
                             for c in dot_record['cases'])
    dot_observations = sum(len(run['samples']) for c in dot_record['cases'] for run in c['mode_runs'])
    stencil_record = read('verification/stencil-bench.json')
    stencil = validate_stencil(stencil_record,ROOT)
    stencil_codegen = validate_stencil_codegen(read('verification/stencil-codegen.json'),stencil_record,ROOT)
    stencil_ratios = [r['times']['direct-unchecked']['median']/r['times']['cpp']['median'] for r in stencil]
    stencil_binary_matches = sum(c['reference']['binary_sha256']==c['binaries']['direct-unchecked']
                                 for c in stencil_record['cases'])
    stencil_observations = sum(len(run['samples']) for c in stencil_record['cases'] for run in c['mode_runs'])

    bugs = defect_counts()
    fuzz = fuzz_campaigns()
    front_replay = read('verification/frontend-boundary-corpus-replay.json')
    front_campaign = front_replay['campaign']
    require(front_campaign.startswith('frontend-') and front_campaign in fuzz,
            'missing boundary frontend campaign')
    front_count, front_files, front_runs = validate_frontend_boundary(
        fuzz[front_campaign], front_replay,
        gzip.decompress((METRICS / f'fuzz-{front_campaign}.log.gz').read_bytes()),
        (METRICS / 'verification/frontend-boundary-corpus.tar.gz').read_bytes(),
        gzip.decompress((METRICS / 'verification/frontend-boundary-corpus-replay.log.gz').read_bytes()), ROOT)
    range_replay = read('verification/range-fuzz-replay.json')
    range_campaign = range_replay['campaign']
    require(range_campaign.startswith('frontend-') and range_campaign in fuzz and range_campaign != front_campaign,
            'missing distinct range frontend campaign')
    seed_old, seed_new, range_files, range_runs = validate_range_fuzz(
        fuzz[range_campaign], range_replay,
        gzip.decompress((METRICS / f'fuzz-{range_campaign}.log.gz').read_bytes()),
        (METRICS / 'verification/range-fuzz-original.log').read_bytes(),
        (METRICS / 'verification/range-fuzz-augmented.log').read_bytes(),
        (METRICS / 'verification/range-fuzz-corpus.tar.gz').read_bytes(),
        gzip.decompress((METRICS / 'verification/range-fuzz-replay.log.gz').read_bytes()), ROOT)
    rows = validate_trials()
    inv = inventory()
    cpu = sum(t['cpu_seconds'] for t in fuzz.values()) / 3600
    replay_files, replay_runs = validate_array_replay(fuzz['array-20261217T112106Z'],
        read('verification/array-corpus-replay.json'),
        (METRICS / 'verification/array-corpus.tar.gz').read_bytes(),
        gzip.decompress((METRICS / 'verification/array-corpus-replay.log.gz').read_bytes()))
    rse_replay = read('verification/array-rse-corpus-replay.json')
    rse_campaign = rse_replay['campaign']
    require(rse_campaign.startswith('arrayrse-') and rse_campaign in fuzz,
            'missing initialization proof campaign')
    rse_files, rse_replays = validate_array_replay(fuzz[rse_campaign], rse_replay,
        (METRICS / 'verification/array-rse-corpus.tar.gz').read_bytes(),
        gzip.decompress((METRICS / 'verification/array-rse-corpus-replay.log.gz').read_bytes()),
        kind='arrayrse')
    parallel_replay = read('verification/parallel-proof-corpus-replay.json')
    parallel_campaign = parallel_replay['campaign']
    require(parallel_campaign.startswith('parallel-') and parallel_campaign in fuzz,
            'missing parallel proof campaign')
    parallel_files, parallel_replays = validate_array_replay(fuzz[parallel_campaign], parallel_replay,
        (METRICS / 'verification/parallel-proof-corpus.tar.gz').read_bytes(),
        gzip.decompress((METRICS / 'verification/parallel-proof-corpus-replay.log.gz').read_bytes()),
        kind='parallel')
    executions = sum(t['executions'] for t in fuzz.values())
    logic = sum(t['executions'] for name, t in fuzz.items() if name.split('-', 1)[0] == 'logic')
    flow = sum(t['executions'] for name, t in fuzz.items() if name.split('-', 1)[0] == 'flow')
    execute = sum(t['executions'] for name, t in fuzz.items() if name.split('-', 1)[0] == 'execute')
    array_runs = sum(t['executions'] for name, t in fuzz.items() if name.split('-', 1)[0] == 'array')
    array_rse_runs = sum(t['executions'] for name, t in fuzz.items() if name.split('-', 1)[0] == 'arrayrse')
    parallel_runs = sum(t['executions'] for name, t in fuzz.items() if name.split('-', 1)[0] == 'parallel')
    source_inputs = executions - logic - flow - execute - array_runs - array_rse_runs - parallel_runs
    crashes = {f for t in fuzz.values() for f in t['crash_artifacts']}
    ratios = [item['ratio'] for item in rows]
    passed = sum(r <= 1.3 for r in ratios)
    hot = sum(bool(t['hot_widths']) for t in ir['kernels'].values())
    total = len(ir['kernels'])
    ab = ir['ab']
    fold = statistics.mean(change(d['raw'], d['folded']) for d in ab.values())
    dce = statistics.mean(change(d['folded'], d['both']) for d in ab.values())
    line = coverage['lines']['percent']
    branch = coverage['branches']['percent']
    median = statistics.median(ratios)
    identities = build_test_inventory(ROOT)
    write('test-inventory.json', identities)
    write('summary.json', dict(distinct_test_identities=identities['unique_test_identities'], source=inv['source'], checks=release['checks'], line_coverage=line,
          branch_coverage=branch, fuzz_executions=executions, fuzz_cpu_hours=cpu, crash_files=len(crashes),
          source_fuzz_executions=source_inputs, logic_fuzz_executions=logic, flow_fuzz_executions=flow,
          execute_fuzz_executions=execute, array_fuzz_executions=array_runs,
          array_rse_fuzz_executions=array_rse_runs, parallel_proof_fuzz_executions=parallel_runs,
          hot_loops=total, vectorized=hot, mean_fold_percent=fold, mean_dce_percent=dce,
          within_target=passed, cases=len(rows), median_ratio=median,
          boundary_cases=len(boundary), matvec_cases=len(matvec), dot_cases=len(dot), stencil_cases=len(stencil),
          comparable_cases=len(rows)+len(boundary)+len(matvec)+len(dot)+len(stencil),
          full_hyperfine_protocol_cases=len(rows)+len(matvec)+len(full_boundary)+len(dot)+len(stencil), exploratory_only_cases=0,
          historical_exploratory_pairs=len(boundary),
          matvec_within_target=sum(r <= 1.3 for r in matvec_ratios),
          dot_within_target=sum(r <= 1.3 for r in dot_ratios),
          stencil_within_target=sum(r <= 1.3 for r in stencil_ratios),
          boundary_within_target=sum(r <= 1.3 for r in full_boundary_ratios),
          boundary_exploratory_within_target=sum(r <= 1.3 for r in boundary_ratios)))
    lines = ['# Axiom verification results', '',
             f'**{passed} of {len(rows)} cases** met the 1.3× C++ kernel time target. '
             f'The median of the per-case ratios was {median:.3f}×. '
             'See the [measured revisions](../bench/README.md#measured-revisions), '
             '[full statistics](BENCHMARKS.md) and [raw trials](trials).', '',
             '## Kernel timings', '',
             'Medians in milliseconds. O3 keeps bounds checks. The last two comparisons use unchecked O3. '
             'Process times, dispersion, NumPy and GFLOP/s are included in the full statistics.', '',
             '|Kernel|Extent|O0|O2|O3|O0 / O3|O3 unchecked|C++|Axiom / C++|Python / Axiom|',
             '|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for r in rows:
        m = r['ms']
        lines.append(f"|{r['kernel']}|{r['n']:,}|{m['o0']:.4f}|{m['o2']:.4f}|{m['checked']:.4f}|"
                     f"{r['o3_over_o0']:.2f}×|{m['axiom']:.4f}|{m['cpp']:.4f}|{r['ratio']:.3f}×|"
                     f"{r['python_speedup']:.1f}×|")
    lines += ['', '### Output storage and the timer', '',
              'The initial trials used implicitly zeroed output. The current trials explicitly prepare '
              'the matrix and stencil outputs before timing. These measurements also span different '
              'compiler revisions and system loads, so they cannot isolate the effect of initialization. '
              '[Original paired comparison](https://github.com/rasulshair/Axiom/blob/502f375c3f586b3de9c4a76409d9ccf883843f6e/metrics/RESULTS.md#output-storage-and-the-timer) · '
              '[Initial trials](initial) · [Separate page fault measurements](first-touch.json)', '',
              '|Case|Initial Axiom ms|Initial C++ ms|Initial ratio|Pre-filled Axiom ms|Pre-filled C++ ms|Pre-filled ratio|',
              '|---|---:|---:|---:|---:|---:|---:|']
    for row in rows:
        key = f"{row['kernel']}-{row['n']}"
        file = METRICS / 'initial' / (key + '.json')
        if file.is_file():
            old = json.loads(file.read_text())
            a, c = (old[k]['kernel']['median_ms'] for k in ('axiom', 'cpp'))
            require(math.isclose(old['axiom']['checksum'], row['checksum'], rel_tol=1e-9), key)
            lines.append(f"|{key}|{a:.4f}|{c:.4f}|{a/c:.3f}×|{row['ms']['axiom']:.4f}|"
                         f"{row['ms']['cpp']:.4f}|{row['ratio']:.3f}×|")
    lines += ['', '## Builds and tests', '',
              f"The [recorded configurations](verification/matrix.json) each passed {release['ctest_count']} CTest entries. "
              f"The release configuration ran {release['checks']} checks. Example and differential checks include multiple flag combinations and do not count distinct programs.",
              '', '|Group|Checks|', '|---|---:|']
    for group in CHECK_GROUPS:
        if group in ('inventory', 'install_local', 'trials', 'campaigns', 'ir_constants') and group not in release:  # Older matrices.
            continue
        lines.append(f'|{group}|{release[group]}|')
    lines += ['', f"Coverage of src/ reached {line:.2f}% of lines and {branch:.2f}% of branches. "
              f"Clang-tidy reported {len(quality['diagnostics'])} actionable project diagnostics across "
              f"{quality['translation_units']} translation units. The progress log includes suppressed header diagnostics.",
              '', '[Tests](verification) · [Coverage](coverage.txt) · [Static analysis](analysis.json)', '',
              'The sanitizer matrix completed without an ASan or UBSan report. '
              'Check the [recorded options](verification/matrix.json) for local settings. '
              'Leak detection was disabled for the original local sandbox. Hosted CI uses its own settings.',
              '', '## Distinct test identities', '',
              f"The [selected identity inventory](test-inventory.json) records {identities['unique_test_identities']} unique IDs backed by passing release logs or validated native archives. This is a conservative inventory, not a proof that every program exercises distinct semantics. Benchmark and fuzz executions, repeated flag/configuration runs, and suites without explicit identity evidence are excluded.",
              'Unit tests use suite/name; Axiom cases use a token fingerprint retaining invalid characters but ignoring comments and formatting. Source hashes, aliases and available expected-result hashes are retained. The release logs establish group outcomes; archived generated cases are additionally matched to their current source and oracle. The result is not an exhaustive test count.',
              '', '|Primary category|Selected identities|', '|---|---:|']
    for category, count in identities['categories'].items():
        lines.append(f'|{category}|{count}|')
    lines += ['', '[Inventory method and replay](../docs/DEVELOPMENT.md#distinct-test-identities).',
              '', '## Fuzz campaigns', '',
              '|Target|Log|Seconds|CPU seconds|Executions|Saved files|Exit|',
              '|---|---|---:|---:|---:|---:|---:|']
    for name, f in fuzz.items():
        lines.append(f"|[{name}](fuzz-{name}.json)|[gzip](fuzz-{name}.log.gz)|{f['seconds']:.1f}|{f['cpu_seconds']:.1f}|"
                     f"{f['executions']:,}|{f['corpus_files']}|{f['returncode']}|")
    lines += ['', f"{executions:,} executions in approximately {cpu:.3f} CPU-hours. "
              f"Source inputs accounted for {source_inputs:,} executions, "
              f"[generated Boolean programs](../docs/DEVELOPMENT.md#generated-boolean-programs) for {logic:,}, "
              f"[generated control flow](../docs/DEVELOPMENT.md#generated-control-flow) for {flow:,}, "
              f"[bounded graph execution](../docs/DEVELOPMENT.md#bounded-graph-execution) for {execute:,}, "
              f"[generated array programs](../docs/DEVELOPMENT.md#generated-array-programs) for {array_runs:,}, "
              f"[initialization proof programs](../docs/DEVELOPMENT.md#coverage-guided-initialization-proof) for {array_rse_runs:,}, and "
              f"[parallel legality proof programs](../docs/DEVELOPMENT.md#coverage-guided-parallel-legality-proof) for {parallel_runs:,}. "
              "Execution counts include repeated inputs. "
              f"Unique crash artifacts recorded across the campaigns numbered {len(crashes)}. "
              'Each archived log covers the compiler at that milestone. '
              'The metadata records any reconstruction of rounded measurements. '
               'Saved files count the corpus on disk at exit, which can differ from the live queue.',
              '', f'The [saved array corpus](verification/array-corpus.tar.gz) contains {replay_files} files. '
              f'The [replay log](verification/array-corpus-replay.log.gz) records {replay_runs} executions '
              'with the current graph frontend and sanitizer-instrumented interpreter. Those replay '
              'executions are deliberately excluded from the campaign total. '
              '[Replay provenance](verification/array-corpus-replay.json).', '' ,
              f'The [saved initialization-proof corpus](verification/array-rse-corpus.tar.gz) '
              f'contains {rse_files} files. The [same-binary replay](verification/array-rse-corpus-replay.log.gz) '
              f'completed {rse_replays} executions, excluded from the campaign total. '
              '[Replay provenance](verification/array-rse-corpus-replay.json).', '',
              f'The [saved parallel-legality corpus](verification/parallel-proof-corpus.tar.gz) '
              f'contains {parallel_files} files. The [same-binary replay](verification/parallel-proof-corpus-replay.log.gz) '
              f'completed {parallel_replays} executions, excluded from campaign totals. The campaign separately '
              'covers bounded local-array graph execution and whole-program alias refusal, not generated native code '
              'or thread race freedom. [Replay provenance](verification/parallel-proof-corpus-replay.json).', '',
              f'The focused [float boundary frontend campaign](fuzz-{front_campaign}.json) '
              f'completed {front_count:,} executions with six additional seeds for decimal rounding, '
              'integer conversion, signed zeros, unordered values and malformed/extreme exponents. '
              f'The [saved corpus](verification/frontend-boundary-corpus.tar.gz) contains {front_files} files; '
              f'the [same-binary replay](verification/frontend-boundary-corpus-replay.log.gz) completed '
              f'{front_runs} executions, excluded from the campaign total. No sanitizer failure was '
              'reported; leak detection was disabled locally. This is frontend robustness, not a numeric execution oracle. '
              '[Preflight and replay provenance](verification/frontend-boundary-corpus-replay.json).', '',
              f'The focused [counted-range frontend campaign](fuzz-{range_campaign}.json) '
              f'completed {fuzz[range_campaign]["executions"]:,} executions with six additional seeds. '
              f'On the same instrumented binary, seed initialization covered {seed_old[0]} versus {seed_new[0]} libFuzzer counters '
              f'and {seed_old[1]} versus {seed_new[1]} features (not source coverage). '
              f'The [deduplicated corpus](verification/range-fuzz-corpus.tar.gz) contains {range_files} files; '
              f'the [same-binary replay](verification/range-fuzz-replay.log.gz) completed {range_runs} executions. '
              'Initialization and replay executions are excluded from the cumulative count. No sanitizer failure '
              'was reported; leak detection was disabled locally. This is a frontend campaign, not a native execution oracle. '
              '[Provenance](verification/range-fuzz-replay.json).', '',

              '', f"The [defect register](../docs/BUGS.md) contains {bugs['entries']} confirmed "
              f"compiler/tooling defect(s), of which {bugs['fixes_with_test']} have documented fixes and existing regression-test references. "
              '[Breakdown by discovery method, phase and severity](bugs.json).', '',
              f'The named-artifact regression records {artifact_observations} red/green observations '
              'for IR, assembly and object emission. A real bounded write failure preserves '
              'the requested old file after the fix; named FIFOs are refused and output symlinks '
              'are replaced without altering their targets. Private permission bits are not broadened. '
              'Baseline FIFO attempts timed out '
              'and are not successful executions. [Raw evidence](verification/named-artifact-regression.json) '
              '· [Regression](../tests/artifact_output.py).', '',
              f'All {artifact_replays} paired artifacts were byte-identical across three examples, '
              'three compiler routes, two optimization levels and four output modes, with identical '
              'native outputs. [Raw replay](verification/named-artifact-binary-replay.json).', '',
              f'The source-path regression records {source_observations} actual baseline/candidate probes '
              'for regular, symlinked, special and missing inputs. The prior FIFO trials timed out; '
              'the corrected compiler rejects them without touching the output. '
              f'All {source_pairs} valid source-path/mode pairs retained identical output bytes. '
              '[Raw evidence](verification/input-path-regression.json) · [Regression](../tests/input_path.py).', '',
              f'The stdout identity regression records {stream_probes} paired stream probes, '
              f'{alias_probes} real named input-alias refusals and {stream_errors} stream-error probes. '
              'A literal dash alias no longer interferes with stdout and actual output bytes are unchanged; '
              'named source aliases remain protected. [Raw evidence](verification/stdout-identity-regression.json) '
              '· [Regression](../tests/stdout_identity.py).', '',
              f'The object stdout regression captured {bad_streams} baseline byte mismatches, including '
              'failed pipe writes and silently corrupted append or positioned output. '
              f'All {good_streams} corrected stream comparisons matched named object bytes, '
              f'{object_errors} actual ENOSPC probes returned errors, and {linked_streams} piped '
              'numerical objects linked and ran with the expected output. '
              '[Raw evidence](verification/object-stream-regression.json) '
              '· [Regression](../tests/object_stream.py).', '',
              f'The inspection stdout regression records {dump_observations} real observations. '
              f'{false_dump_success} baseline false-success write failures were corrected '
              f'({corrected_dumps} candidate failures reported); ordinary dump bytes and source diagnostics '
              'are unchanged. [Raw evidence](verification/dump-output-regression.json) '
              '· [Regression](../tests/dump_output.py).', '',
              f'The native permission regression reproduces a private 0700 executable being replaced with 0755. '
              f'{native_mode_cases} actual replacement cases across direct/graph routes and two umasks '
              'preserve the previous group/other access ceiling and run successfully. '
              f"All {len(native_mode_binary['results'])} representative native binary/output pairs match. "
              '[Regression data](verification/native-mode-regression.json) '
              '· [Artifact replay](verification/native-mode-binary-replay.json) '
              '· [Test](../tests/native_mode.py).', '',
              f'The literal temporary-path regression recorded {literal_path_failures} baseline failures '
              f'and {literal_path_cases} successful candidate cases across direct/graph routes, native, '
              'LLVM, assembly and object output. The percent-bearing directory or TMPDIR remains literal. '
              'All ordinary-path artifact hashes match across the two compiler builds; the candidate '
              'preserves private access, cleanup and native output. '
              '[Raw observations](verification/literal-path-regression.json) '
              '· [Test](../tests/literal_temp_paths.py).', '',
              f'{float_edge_cases} distinct floating boundary programs passed {float_edge_rows} exact native comparisons '
              'with the accepted compiler and six current routes at O0/O1/O2/O3. '
              'The cases cover subnormals/decimal ties, integer-to-f64 rounding, signed zero across joins and loops, '
              'and NaN/infinity arithmetic and comparisons. Routes and levels are not counted as separate identities. '
              '[Raw observations](verification/float-edges.json) · [Test](../tests/float_edges.py).', '',
              f'{range_cases} distinct counted-range programs passed {range_rows} exact native comparisons '
              'with the accepted compiler and six current routes at O0/O3. The independently expected '
              'outputs and traps cover once-only ordered bound evaluation, snapshots, empty/reversed ranges, '
              'shadowed indices and signed extremes. Routes and levels are not separate identities. '
              '[Raw observations](verification/range-bounds.json) · [Test](../tests/range_bounds.py).', '',
              f'{heap_cases} distinct storage/ownership programs passed {heap_native} complete native '
              f'comparisons and {heap_audits} separately linked allocation-audit comparisons '
              'against the accepted reference and current direct/graph routes at O0/O3. '
              'Rank-one and rank-two storage thresholds, zeroing, recursion, forwarded aliases, '
              'early returns and zero-trip loops retain exact outputs. A GNU-link wrapper around '
              'the real runtime requires exact allocation sizes and LIFO lifetimes; repeat routes '
              'and audits do not multiply the source count. '
              '[Raw observations](verification/heap-boundaries.json) · [Test](../tests/heap_boundaries.py).', '',
              f'{variance_cases} distinct population-variance inputs passed {variance_rows} complete native '
              'comparisons against the accepted reference and current direct/graph routes at O0/O3. '
              'The exact rational oracle includes large common offsets, an edited outlier, constant data, '
              'negative offset and reversed order. A separately built C++ shifted two-pass reference '
              'matched the original example. This is a checked example, not a timing or general error bound. '
              '[Raw observations](verification/variance-example.json) · [Example](../examples/variance.ax).', '',
              f'The [long-expression regression](verification/long-expressions.json) identifies '
              f'{long_failures} baseline sanitizer stack-overflow failures across the '
              'direct and graph native paths. All other baseline controls passed. '
              f'All {long_rows} candidate observations for {long_programs} source programs '
              'matched their exact output, with no compiler or program stderr. '
              'Current release output must confirm every route and optimization level. '
              '[Test](../tests/long_expressions.py).', '',
              '## Code inventory', '',
              f"{inv['source']:,} C++ code lines across src/ and include/. Tests have "
              f"{inv['tokei']['tests']} lines recognized by tokei and {inv['axiom_lines']['tests']} "
              f"additional Axiom lines. The frontend has {len(inv['ast'])} AST node kinds, "
              f"{len(inv['tokens'])} token categories and {len(inv['diagnostic_prefixes'])} distinct "
              'diagnostic string prefixes. [Inventory](inventory.json) · [File statistics](loc.json)', '',
              '|Component|Code lines|', '|---|---:|']
    lines.extend(f'|{key}|{count}|' for key, count in inv['tokei'].items())
    front = ir['frontend']
    lines += ['', '## Compilation', '',
              f"On {front['lines']:,} generated lines the median sum of the lexer, parser and type checker "
              f"times yielded {front['lines_per_sec']:,.0f} lines per second. Wall times for compilation "
              'include process launch and linking, with one invocation at each level.', '',
              f"LLVM reported vectorization for {hot}/{total} hot loops ({100*hot/total:.1f}%) in the "
              'no-inline probe. Inlining is enabled in timed builds. A dash indicates no successful loop '
              'vectorization remark for the kernel. [Phase data, widths and remarks](ir.json)', '',
              '|Case|O0 ms|O2 ms|O0 bytes|O2 bytes|Double lanes|', '|---|---:|---:|---:|---:|---:|']
    for name, t in ir['kernels'].items():
        a, b = t['-O0'], t['-O2']
        lines.append(f"|{name}|{a['wall_ns']/1e6:.2f}|{b['wall_ns']/1e6:.2f}|{a['bytes']}|"
                     f"{b['bytes']}|{max(t['hot_widths'], default='—')}|")
    lines += ['', '## Handwritten passes', '',
              f"Folding reduced instruction counts by {fold:.2f}% on average before LLVM optimization. "
              f"DCE removed a further {dce:.2f}% relative to the folded programs. Both values are arithmetic "
              'means of per-program reductions and include test inputs. Code size and runtime are measured separately.',
              '', '|Input|Raw IR|Folded|Reduction|After DCE|Reduction|', '|---|---:|---:|---:|---:|---:|']
    for name, v in ab.items():
        x, y, z = v['raw'], v['folded'], v['both']
        lines.append(f'|{name}|{x}|{y}|{change(x, y):.2f}%|{z}|{change(y, z):.2f}%|')
    lines += ['', '## Experimental scalar graphs', '',
              f'The [native comparison](verification/scalar-paths.jsonl) contains {len(observations)} observations '
              f'of {programs} distinct input hashes. Each input ran at O0 and O3 through the accepted reference, '
              'the direct backend and the graph with dead store elimination off and on. '
              'Replay checks each status and output against the expected answer. '
              '[Reproduction](../docs/DEVELOPMENT.md#comparing-native-scalar-paths)', '',
              'Each column compares dead store elimination off → on. Times are medians across six invocations. '
              'The compiler measurements add no runtime benchmark cases. '
              '[Phase samples](verification/dead-stores.json) · '
              '[Method](../bench/README.md#scalar-dead-store-comparison)', '', *scalar_table]
    lines += ['', '## Scalar constant propagation', '',
              f'The [native comparison](verification/constant-paths.jsonl) records {len(constants)} outcomes '
              f'for {constant_programs} distinct input hashes, two levels and six routes. '
              'The routes use the accepted reference, direct lowering, or the scalar graph with each pass combination. '
              'Every output and trap must match the independently specified answer. '
              'These counts are separate from the earlier scalar comparisons; repeated routes do not count as distinct tests.', '',
              'The [phase samples](verification/constant-phases.json) isolate scalar passes with AST folding and DCE disabled. '
              'O0 and O2 use identical initial graphs. Times are medians of six measured invocations. '
              'The table describes compiler work and LLVM instruction counts; it does not establish native runtime speedups.', '',
              *constant_table]
    lines += ['', '## Scalar calls', '',
              f'The [call comparison](verification/call-paths.jsonl) records {len(calls)} outcomes '
              f'for {call_programs} distinct source hashes, two optimization levels and six routes. '
              'It checks forward and recursive calls, evaluation order, preserved effects, signed zero, '
              'NaN comparisons and trap locations. These are correctness results, not performance cases.']
    lines += ['', '## Constant analysis scaling', '',
              'The [scaling records](verification/constant-scale.json) compare dumps of generated '
              'sequential branches before and after filtering facts at block boundaries. '
              'Every optimized dump must be byte-identical across the two implementations. '
              'Times and peak resident set sizes are medians of five child processes pinned to one core; '
              'one warmup per setting is excluded. These are compiler measurements, not numerical '
              'runtime comparisons. Shared-host conditions limit generalization.', '', *scale_table]
    lines += ['', '## Scalar math built-ins', '',
              f'The [built-in comparison](verification/builtin-paths.jsonl) records {len(builtins)} outcomes '
              f'for {builtin_programs} distinct input hashes, two levels and six routes. '
              'It checks scalar math, NaN handling, signed zero, trapping arguments and clock reads '
              'that must remain after dead-store elimination. Clock values are not compared or timed; '
              'the numerical example checks monotonic order. These are correctness results.']
    lines += ['', '## Scalar procedures', '',
              f'The [procedure comparison](verification/procedure-paths.jsonl) records {len(procedures)} outcomes '
              f'for {procedure_programs} distinct inputs, two levels and six routes. It checks implicit and '
              'explicit void returns, recursion, return expressions with effects, discarded trapping '
              'expressions and empty procedures. These are correctness results.']
    lines += ['', '## Fixed-array graph comparison', '',
              f'The [array comparison](verification/array-paths.jsonl) records {len(arrays)} outcomes '
              f'for {array_programs} distinct inputs, two levels and six routes. It covers numerical '
              'kernels, allocation lifetimes, aliases and ordered bounds traps. '
              'The separate positive unchecked checks are excluded from the recorded count. '
              'These are correctness results, not timings.']
    measured = graph_runtime_header['revision']
    lines += ['', '## Numerical runtime on the experimental graph', '',
              f'The [paired raw observations](verification/graph-runtime.jsonl.gz) use '
              f'[{measured[:7]}](https://github.com/rasulshair/Axiom/commit/{measured}) '
              f'and {graph_runtime_header["samples"]} measured rounds after one warmup per mode. '
              'The flags and input, compiler and binary digests are in the archive. '
              'The independent C++ checksum matched every native run. '
              'Ratios above 1 indicate a slower graph run. Checked and explicit unchecked results '
              'are kept separate. See the [protocol](../bench/README.md#experimental-graph-runtime-comparison). '
              'This shared-host experiment revisits the existing twelve benchmark cases and '
              'does not enlarge the case count. No pass is enabled by default.', '',
              *graph_runtime_rows]
    lines += ['', '## Verified graph array alias information', '',
              f'The [native observations](verification/alias-paths.jsonl) contain {len(alias_paths)} outcomes '
              f'from {alias_programs} input hashes, including repeated and recursively forwarded references. '
              'The graph emits LLVM noalias attributes only for closed-program callees whose statically present call sites '
              'prove disjoint array arguments. This is an Axiom analysis; LLVM performs the subsequent vectorization.',
              '', '## Paired alias proof runtime', '',
              'The [raw observations](verification/alias-runtime.jsonl.gz) compare compilers whose recorded '
              'source inventories differ only in graph lowering. The before compiler uses '
              '[e5a66d7](https://github.com/rasulshair/Axiom/commit/e5a66d711064d226115acddd9f4e60295384a439). '
              'All 300 measured processes and 60 warmups matched independent C++ checksums, revisiting the '
              'same twelve cases. Ratios above 1 are slower. Both beneficial and adverse changes are retained; '
              'these shared-host timings do not establish a universal speedup. '
              '[Method](../bench/README.md#paired-graph-alias-comparison).', '', *alias_rows,
              '', '## Hot kernel code generation', '',
              'The [recorded LLVM IR, remarks and assembly](verification/alias-codegen.json.gz) '
              'use the same compiler digests with inlining disabled for inspection, unlike the timed builds. '
              'The counts describe static instructions, not executed operations. LLVM selects the vector width; '
              'the compiler adds no forced vectorization hints on this path. A dash means no successful hot-loop '
              'vectorization remark. The ordered dot-product reduction remains scalar.', '', *codegen_rows]
    lines += ['', '## SIMD boundaries and ordered reductions', '',
              f'The [native results and hot kernel evidence](verification/simd-paths.jsonl.gz) contain '
              f'{simd_observations} outcomes from {simd_programs} distinct source extents and eight routes, including '
              'the [accepted reference compiler](https://github.com/rasulshair/Axiom/commit/d0daefdde1502682b19a494c4e697a227745a6b8). '
              'The independent model compares every printed element, rather than only a checksum. '
              'It checks short and partial-vector loops, odd matrix row strides, a partially updated row, '
              'overlapping and disjoint arrays with loop-carried dependencies, and cancellation-sensitive sums. '
              'The 65-column graph inspection verifies four-lane AVX2 LLVM remarks, 8-byte-aligned vector '
              'loads/stores, packed YMM instructions, conservative overlapping-reference attributes and '
              'a non-reassociated scalar sum. This is a code-generation and correctness test; '
              'no new runtime benchmark case or speedup is counted.']
    lines += ['', '## Explicit matrix tiling experiment', '',
              'The [raw paired samples](verification/tiling-runtime) use the compiler at '
              f'[{tiling_header["revision"][:7]}](https://github.com/rasulshair/Axiom/commit/{tiling_header["revision"]}). '
              'Each shape and tile configuration uses identical data and ordered additions on both source variants. '
              'The C++ i-j-k oracle and an independent periodic integer model agree with the binary64 output digest '
              'of every process; the separate [correctness suite](../tests/ir_tiling.py) records '
              f'{tiling_observations} [native comparisons](verification/tiling-correctness.log), including the accepted '
              'reference, and tests nonzero output initialization '
              'and cancellation-sensitive inputs. One warmup and eight paired observations per route and variant '
              'were recorded on a pinned core. Only kernel time is compared; printing every output element occurs '
              'outside that timer. Ratios above 1 are slower. These are source transformations, not Axiom compiler '
              'optimizations or a new timed C++ baseline. The original twelve-case baseline inventory is unchanged. '
              '[Method and replay](../bench/README.md#explicit-matrix-tiling).', '', *tiling_results]
    lines += ['', '## Full-width inner loop experiment', '',
              'The [follow-up records](verification/row-blocks-runtime) repeat the same compiler, data and graph flags '
              'while comparing untiled, three-axis and i/k-blocked kernels. The latter keeps the full-width inner j loop. '
              f'All {row_observations} [small native comparisons](verification/row-blocks-correctness.log) '
              'matched both independent arithmetic models, including the accepted reference. The timing experiment '
              'records six rotated measured samples and one warmup per mode. Every matrix output matched exactly. '
              'All ratios compare medians with the untiled mode on the same route. The smaller row/k ratios are not '
              'universal speedup claims; the adverse case remains. The baseline case count is unchanged.', '', *row_timing,
              '', '### Hot-kernel code generation', '',
              'The same records retain full LLVM remarks, emitted arithmetic mnemonic traces and full hot-function '
              'hashes. Widths describe successful LLVM loop-vectorization remarks; a dash means no successful remark. '
              'The instruction counts are static, not dynamic. FP reorder means LLVM reported a failed attempt to '
              'prove safe floating-point reordering; it is not a change to language semantics. At 128/32, the three-axis '
              'kernel has no packed add/multiply instructions, while full-width j has eight-lane remarks and packed '
              'arithmetic. This observation does not independently establish cache misses or a general profitability '
              'model. [Method](../bench/README.md#keeping-the-full-width-inner-loop).', '', *row_codegen]
    lines += ['', '## Bounded runtime prototype', '',
              'The separate C11 worker-team library was initially tested without compiler integration. '
              'The [standalone verification record](verification/parallel-runtime.json) pins the source and '
              'test hashes, build flags and outcomes of Clang ASan/UBSan, GCC release, Clang TSan and '
              'instrumented coverage runs. The [runtime tests](../tests/parallel_runtime.c) cover exact '
              'range partitioning, overlapping and reentrant dispatch, repeated reuse, independent teams, '
              'overflow-sized ranges and injected setup failures. The worker count includes the caller. '
              'Unsuccessful setup rolls back and selects serial execution before any callback executes.',
              '', '|Runtime-only coverage|Covered|Total|Percent|', '|---|---:|---:|---:|',
              *[f"|{kind}|{parallel[kind]['covered']}|{parallel[kind]['count']}|{parallel[kind]['percent']:.2f}%|"
                for kind in ('lines', 'branches')],
              '', 'Coverage is measured only for the standalone runtime translation unit and is not '
              'combined with compiler coverage. ASan leak detection was disabled locally; TSan did not '
              'report a race in the exercised workloads. This is not proof of a parallelizing compiler, '
              'general thread safety or improved numerical performance. '
              '[Design and constraints](../docs/DESIGN.md#bounded-worker-team-prototype).']
    lines += ['', '### Creation and reused numerical dispatch', '',
              'A [standalone C benchmark](../bench/cpp/parallel_dispatch.c) uses the runtime at '
              f'[{dispatch_header["revision"][:7]}](https://github.com/rasulshair/Axiom/commit/{dispatch_header["revision"]}). '
              'Each callback writes one disjoint interval of a fixed input pair, computing a[i]+2*b[i] '
              'without reassociation or reduction. All outputs are checked outside each timer, and overwritten '
              'with a sentinel before the next dispatch. The pinned [raw records](verification/parallel-dispatch.jsonl) '
              'include creation, first dispatch, five reused dispatches and teardown in every process, plus host, '
              'flags, source and binary hashes. Four rotated process rounds were recorded with one, two, four '
              'and eight workers on the same eight-logical-CPU mask. Creation does not include waiting for '
              'each worker to start; the first dispatch may include that delay. Ratios compare the median '
              'reused dispatch with serial on the same extent, including synchronization. Small ranges '
              'regress sharply; the million-element case benefits from reuse on this host, with substantial '
              'dispersion and no monotonic benefit from eight workers. No Axiom compiler kernel was parallelized in this standalone experiment '
              'and these are not additional multi-language benchmark cases. '
              'A separate [TSan smoke run](verification/parallel-dispatch-tsan.json) passed the nine small '
              'full-output cases and eight invalid arguments with no race diagnostics. '
              '[Reproduce](../bench/README.md#bounded-runtime-dispatch).', '', *dispatch_results]
    lines += ['', '## Read-only independent-loop legality analysis', '',
              'The [typed-graph analysis](../src/ir/parallel.cpp) identifies narrow canonical '
              'constant-bounded loops without changing the graph or emitting a parallel callback. '
              'It requires a single body block, exact induction indices, disjoint read/write references '
              'and a small nontrapping arithmetic subset. Unproved aliases, recurrences, observable effects, '
              'unsupported control flow and loop-defined SSA values escaping the loop are rejected. '
              'The [unit tests](../tests/unit/parallel.cpp) include verified graph counterexamples, '
              'and the [CLI test](../tests/parallel_proof.py) exercises inspection and serial native outputs. '
              '[Fresh quick-start output](verification/parallel-proof-quickstart.log) records the editable example.',
              '', '|Analysis source coverage|Covered|Total|Percent|', '|---|---:|---:|---:|',
              *[f"|{kind}|{proof_coverage[kind]['covered']}|{proof_coverage[kind]['count']}|{proof_coverage[kind]['percent']:.2f}%|"
                for kind in ('lines', 'branches')],
              '', 'Coverage is included in the compiler-wide scope, not the separate runtime figure. '
              'The inspector does not select workers or imply that a candidate is fast. '
              '[Design](../docs/DESIGN.md#read-only-independent-loop-legality-analysis).']
    lines += ['', '## Opt-in compiled independent kernels', '',
              'The [native lowering](../src/irgen/lower.cpp) outlines only an exact verified candidate when '
              'explicitly requested through the graph path. Worker count one retains the ordinary serial graph. '
              'The caller owns a single synchronous team and passes it through internal calls; the default '
              'compiler path is unchanged. In the [compiled kernel experiment](../bench/measure_compiled_parallel.py), '
              'the source computes out[i]=a[i]+2*b[i] with the same optimization flags and inputs for every '
              'requested worker count. Source timing excludes allocation, initialization, team setup, output '
              'verification and teardown; first dispatch can include workers waking. Four rotated rounds, '
              'each with one first and five reused calls, compare requested counts on the same pinned CPU mask. '
              'Every call checks every output, the final full vector must match an independent periodic oracle, '
              'and raw stdout hashes are replayed from those expected bytes plus actual saved timing lines. '
              'The runtime can silently fall back to serial after setup failure; actual worker count was not '
              'instrumented in this compiled experiment. Ratios are therefore for requested counts, not '
              'a guarantee of concurrency. The observed small-range overhead and nonmonotonic large-range '
              'results do not justify an automatic threshold or a general speedup.',
              '[Raw records](verification/compiled-parallel.jsonl); '
              '[method](../bench/README.md#compiled-parallel-kernels).', '',
              *[row.replace('|Workers|', '|Requested workers|') for row in compiled_results],
              '', f'A separate [race verification](verification/compiled-parallel-race) marked all emitted '
              f'function definitions for Clang ThreadSanitizer, confirmed memory-access instrumentation within '
              f'the outlined callback, then compiled and executed {race_cases} cases with {race_elements:,} '
              'element outputs checked exactly. No sanitizer diagnostics were recorded. This verifies those '
              'instrumented workloads, not general race freedom or a production-build sanitizer claim. '
              'No additional comparable multi-language cases are counted. '
              '[Design](../docs/DESIGN.md#explicit-native-parallel-lowering).']
    lines += ['', '## Compiled worker counts and observed setup/teardown', '',
              f'The [observed-team cohort](../bench/measure_compiled_team.py) reuses the same two compiled numerical '
              f'workloads with every explicit scalar and scheduling option enabled and no inlining. '
              f'The {team_binaries} compiled extent/worker combinations produced {team_observations} verified process '
              f'observations on {len(team_header["host"]["affinity"])} pinned logical CPUs on the recorded shared host '
              f'({team_header["host"]["cpu"]}). Four rotated rounds measure one first and five reused calls per process. '
              'A link-only observer records actual successful team size and normal creation/destruction separately, '
              'outside the source kernel timer; unexpected serial fallback invalidates an observation. All timed calls '
              'check every element, and actual final stdout, raw stderr and emitted IR are retained. One-worker serial '
              'graph has no team; setup and teardown are not applicable. Team size does not establish active worker '
              'occupancy. First dispatch can include workers reaching their wait loops; shared-host dispersion and '
              'explicit scheduling limit generalization. This is not a comparison against the differently flagged '
              'historical timings, an automatic worker threshold, or a new comparable workload.', '',
              '|Extent|Observed team size / serial|Creation (µs)|First call (µs)|Reused calls (µs)|Teardown (µs)|Reused / serial median|',
              '|---:|---:|---:|---:|---:|---:|---:|']
    def phase(value):
        if value is None:
            return '—'
        med,lo,hi=value
        return f'{med:.3f} ({lo:.3f}–{hi:.3f})'
    for (n,w),r in team_results.items():
        lines.append(f"|{n:,}|{w if w>1 else 'serial'}|{phase(r['setup'])}|{phase(r['first'])}|"
                     f"{phase(r['steady'])}|{phase(r['teardown'])}|{r['ratio']:.3f}×|")
    lines += ['', 'Phase values are median (min–max) of the actual samples. '
              '[Structured records](verification/compiled-team.jsonl) · '
              '[Raw IR and complete output](verification/compiled-team-raw.zip) · '
              '[Reproduction](../bench/README.md#observed-compiled-team-lifecycle).']
    lines += ['', '## Local compiler inspection workflow', '',
              f'The [browser record](verification/playground-browser.json) pins exact viewer/test sources, '
              f'the local compiler binary and Chromium {playground["browser"]}. The '
              '[raw browser output](verification/playground-browser.log) confirms real CFG edges and rendered '
              'arrows, instruction and diagnostic locations, edited source, before/after scalar passes, '
              'both LLVM routes, assembly, recovery and a 390 px viewport. No external requests or page errors '
              'were observed. The [HTTP and compiler adapter tests](../tests/playground.py) also verify the '
              'loopback Host/Origin/session boundary, bounded process output and time, and rejection of '
              'execution requests. This is a local technical workflow test, not independent adoption, '
              'a performance metric or a security audit. Compiler coverage excludes the separate Python/JS viewer. '
              f'The [updated browser record](verification/playground-unroll-browser.json), Chromium {playground_unroll["browser"]}, '
              'rechecks the established workflow and exact default, late-unroll LLVM IR and disabled-ordinary '
              'assembly against the local compiler adapter. Incompatible modes reset the opt-in policy; '
              'stale output is cleared. The same local network/viewport and page-error checks passed. '
              f'The [new SLP workflow](verification/playground-slp-browser.json), Chromium {playground_slp["browser"]}, preserves both historical workflows and adds the editable matrix-vector example, exact default/SLP LLVM and combined late-unroll assembly, stale output clearing, and reset on incompatible route/level/view. The 390 px layout had no page errors or external requests. Historical browser records remain pinned to their actual source revisions. '
              f'The [located-remarks browser workflow](verification/playground-remarks-browser.json), Chromium {playground_remarks["browser"]}, rechecks all three preceding workflows and demonstrates exact LLVM/assembly, correct source navigation, empty remarks and invalidation across option changes, with no page errors or external requests. '
              'A [separate clean test-disabled checkout](verification/playground-slp-clean-20270101-late-cleanup.json) ran the matrix-vector and variance launchers and real loopback viewer with five examples and the SLP option; input hashes match the compiler and viewer sources. This is a supported-toolchain smoke check, not independent adoption. '
              '[Reproduce](../docs/PLAYGROUND.md).', '',
              f'The local HTTP regression reproduced {http_failures} baseline disconnects and '
              f'{http_cases-http_failures} passing controls. All {http_cases} candidate HTTP requests returned '
              'the expected JSON response and status, with no stderr or traceback. The valid graph request '
              'after malformed requests still succeeded. ASCII framing and bounded integer decoding '
              'preserve the local-only inspection boundary. The earlier browser records refer to their '
              'historical revisions. Current verification is real HTTP and the clean test-disabled workflow. '
              '[Raw observations](verification/playground-http-regression.json) · [Test](../tests/playground_http_bounds.py).', '',
              f'The [grouped-edit browser record](verification/playground-grouped-browser.json) pins the newer verified compiler revision 5c0cd8f. '
              f'{grouped_browser[0]} inspections in real Chromium checked {grouped_browser[1]} exact diagnostic clicks and the restored LLVM output after three ordinary edits. '
              'No external requests or page errors were recorded. [Reproduce the separate workflow](../docs/DEVELOPMENT.md#grouped-expression-browser-recovery). '
              'This adds no distinct native test identities or adoption evidence.', '',
              f'The [source-coordinate red/green record](verification/coordinate-browser-green.json) checks '
              f'{coordinates[0]} erroneous edits and {coordinates[1]} diagnostic clicks in real Chromium. '
              f'The [baseline](verification/coordinate-browser-red.json) displayed only the first byte of '
              f'a selected multibyte character for {coordinates[2]} clicks; the fixed editor displays the full '
              'selected byte range. EOF carets and compiler coordinates are unchanged; the repaired LLVM '
              'is identical in both runs. No page errors or external requests, no new native identities. '
              '[Reproduce](../docs/DEVELOPMENT.md#source-coordinate-browser-recovery).', '',
              f'The [off-screen source navigation workflow](verification/scroll-browser-green.json) '
              f'checks {scroll[0]} real diagnostic selections at desktop and narrow viewport widths. '
              f'The [baseline](verification/scroll-browser-red.json) left {scroll[1]} selected targets '
              'outside the editor viewport; every candidate target was revealed, including empty EOF '
              'after horizontal scrolling. No external requests or page errors. '
              '[Reproduce](../docs/DEVELOPMENT.md#revealing-off-screen-source-locations).', '',
              f'The [long-output layout workflow](verification/layout-browser-green.json) checks {layout[0]} '
              f'LLVM and assembly inspections at three viewport widths. The [baseline](verification/layout-browser-red.json) '
              f'expanded the desktop document and source editor in {layout[1]} inspections instead of containing output. '
              'The fixed viewer retains a bounded editor, scrollable complete output and visible source-located remarks. '
              'Output digests are identical across all comparisons; no external requests or page errors. '
              '[Reproduce](../docs/DEVELOPMENT.md#containing-long-inspection-output).', '',
              f'The [source-download workflow](verification/download-browser-green.json) checks {download[0]} '
              f'actual Chromium downloads and {download[1]} native executions of an edited matrix-vector source. '
              'The exact UTF-8 bytes are preserved, and direct O3 and opt-in graph/SLP runs outside the checkout '
              'print 12, 32 and 52. The browser makes no request for the download, changes no inspection output '
              'and does not execute the program. [Baseline](verification/download-browser-red.json) · '
              '[Reproduce](../docs/DEVELOPMENT.md#downloading-edited-source).', '',
              f'The [population-variance viewer workflow](verification/variance-viewer-green.json) checks {variance_viewer[0]} '
              f'original/edited numerical sources and {variance_viewer[1]} native executions through direct and graph O3. '
              'The production loopback viewer exposes the existing fixed example, inspects its typed loop and LLVM, '
              'and saves exact source bytes. Results match a rational arithmetic oracle: mean 1000000000004 and variance 5, '
              'then mean 1000000000005 and variance 14. No external requests or page errors; no new benchmark or fuzz claim. '
              '[Baseline](verification/variance-viewer-red.json) · [Reproduce](../docs/DEVELOPMENT.md#population-variance-in-the-viewer).', '',
              f'The [explicit compiler-path workflow](verification/launcher-path-green.json) fixes {launcher_path[0]} '
              f'bare relative filename failures and checks {launcher_path[1]} launcher observations across four '
              'path forms and check/direct/graph execution. The current driver and relocated install checks '
              'revalidate the behavior. The explicit compiler is used relative to the caller, without PATH lookup. '
              '[Baseline](verification/launcher-path-red.json) · [Reproduce](../docs/DEVELOPMENT.md#explicit-compiler-paths).']
    lines += ['', '## Generated native parallel differential checks', '',
              f'The [binary64 worker oracle](../tests/parallel_float_edges.py) checks {parallel_float[0]} distinct '
              f'source programs across {parallel_float[1]} native observations including the exact-main direct '
              f'reference, with {parallel_float[2]} observed callback IR shapes. '
              'The independent arithmetic source includes signed zeros, subnormals, overflow, NaN, and '
              'separate multiply/add rounding; the square-root source must remain serial. '
              'The explicit SLP and unroll schedules are tested at O3 around eight-element and '
              '32-worker boundaries; no automatic scheduling or specific vector width is inferred. '
              'Requested workers do not establish actual worker counts. [Raw output and LLVM IR](verification/parallel-float-edges.json.gz).', '',
              f'The [combined scalar/scheduling regression](../tests/parallel_float_composed.py) verifies '
              f'{parallel_composed[0]} existing binary64 programs across {parallel_composed[1]} installed native observations '
              f'including separate main direct O3 and candidate direct O3, with {parallel_composed[2]} actual callback IR shapes. '
              'Both scalar passes, SLP and late unroll are explicit, together, on serial and requested-32-worker graph paths. '
              'Refused programs remain serial. These are existing identities, not new source programs, worker-participation or timing measurements. '
              '[Raw output and IR](verification/parallel-composed.json.gz) · [Installed provenance](verification/ubuntu-20261229-composed-provenance.json).', '',
              f'The [all-pass native race and fallback check](../scripts/verify_parallel_composed_race.py) instruments all '
              f'{parallel_composed_race[0]} eligible existing binary64 shapes across {parallel_composed_race[1]} native TSan runs '
              'plus separate direct O3 references. Normal runs observed 31 creations and joins; injected second-create failure '
              'observed one creation and one join before synchronous fallback. All native outputs matched the oracle, and no TSan diagnostics appeared. '
              'This is tested race/fallback behavior, not general race freedom or a count of active processing threads. '
              '[Raw instrumented IR and outputs](verification/parallel-composed-race.json.gz).', '',
              f'The [composed-schedule race check](../scripts/verify_parallel_schedule.py) verified '
              f'{parallel_schedule[0]} existing binary64 source shapes in {parallel_schedule[1]} instrumented native runs '
              'with explicit SLP and late unroll at O3, plus two direct O3 reference runs. In normal runs the test-only wrapper observed 31 successful '
              'thread creations and joins; after intentionally failing the second creation, it observed one successful '
              'creation and join. Both paths matched the independent oracle and no TSan diagnostic appeared. '
              'The result verifies these observed runs, not general race freedom, worker utilization or speedup. '
              '[Raw IR, output and lifecycle evidence](verification/parallel-schedule-race.json.gz).', '',
              f'The [deterministic generator](../tests/parallel_generated.py) executed {generated_native[0]} distinct '
              f'source programs in {generated_native[1]} native modes (direct O3, serial graph, requested-four-worker '
              'O0/O3 and both scalar passes). The exact typed-graph legality marker matched the independent '
              f'expectation: {generated_native[2]} outlined kernels and '
              f'{generated_native[0]-generated_native[2]} rejected kernels. All full output bytes, '
              'including negative zero, matched the independently constructed arithmetic oracle. '
              f'The {generated_native[3]} trapping cases also matched exact source location, diagnostic and exit code '
              'for every mode. The programs cover multiple outputs, repeated stores, nonmultiple lengths, '
              'heap-sized arrays, repeated and forwarded aliases, shifted access, dynamic bounds and ordered '
              'reductions. The [raw records](verification/parallel-generated.jsonl) pin source and compiler '
              'hashes, graph outline observations, mode outcomes and independently replayed stdout/stderr '
              'digests. Repeated modes do not count as distinct programs; these are not timed cases or '
              'additional libFuzzer executions. [Reproduce](../docs/DEVELOPMENT.md#generated-native-parallel-differential).', '',
              f'The [complete explicit composition](../tests/parallel_generated_composed.py) checks the same '
              f'{generated_composed[0]} programs in {generated_composed[1]} installed native observations, including the separately '
              f'installed direct O3 reference, with {generated_composed[2]} observed dispatch shapes. '
              f'All {generated_composed[3]} trapping observations matched the exact prior stdout, source coordinate, '
              'diagnostic and exit status. Alias, dependent, dynamic, ordered-reduction and trapping kernels remain serial. '
              'These are additional mode observations, not additional source identities or timing measurements. '
              '[Raw output and IR](verification/parallel-generated-composed.json.gz) · '
              '[Installed provenance](verification/ubuntu-20261230-generated-composed-provenance.json).', '',
              f'The [generated race and fallback verifier](../scripts/verify_parallel_generated_race.py) instruments all '
              f'{generated_race[0]} eligible generated callbacks, with {generated_race[1]} normal and second-create-failure native TSan observations. '
              'The separate direct O3 references and both instrumented runs matched exact output; each normal team created and joined 31 '
              'threads, while injected partial setup created and joined one before synchronous fallback. No TSan diagnostic appeared. '
              'These observations do not establish general race freedom, active utilization or speedup. '
              '[Raw instrumented IR and outputs](verification/parallel-generated-race.json.gz).', '',
              f'The [dependent multi-dispatch inputs](../tests/parallel_multi_dispatch.py) add {multi_dispatch[0]} distinct '
              f'source identities and {multi_dispatch[1]} installed native observations. There are {multi_dispatch[2]} '
              f'static dispatch sites across parallel observations and {multi_dispatch[3]} precise post-dispatch trap observations. '
              'The same-array shift remains serial and exact output follows its sequential dependency. '
              '[Raw native results](verification/parallel-multi-dispatch.json.gz) · '
              '[Installed provenance](verification/ubuntu-20261230-multi-dispatch-provenance.json).', '',
              f'The [test-only dynamic wrapper](../tests/parallel_multi_dispatch_wrapper.c) observed three successful '
              f'dependent dispatches in each of {multi_race[1]} actual TSan runs across {multi_race[0]} nontrapping sources. '
              'First, second, first callback identity, team pointer, extent and team size were stable as expected; '
              '32-worker teams and null-team synchronous fallback both matched the independent output. '
              'Both callback bodies contained TSan read/write instrumentation. These observations are not general race-freedom '
              'or performance claims. [Raw instrumented results](verification/parallel-multi-dispatch-race.json.gz).']
    parallel_o2 = validate_parallel_o2(
        json.loads(gzip.decompress((METRICS/'verification/parallel-o2-composed.json.gz').read_bytes())),
        ROOT, (METRICS/'verification/release-detail.log').read_text())
    parallel_o2_race = validate_parallel_o2_race(
        json.loads(gzip.decompress((METRICS/'verification/parallel-o2-race.json.gz').read_bytes())), ROOT)
    lines += ['', '### Complete parallel composition at O2', '',
              f'The [O2 native regression](../tests/parallel_o2_composed.py) exercises {parallel_o2[0]} existing '
              f'generated, binary64 and successive-dispatch source programs in {parallel_o2[1]} installed observations, '
              f'including {parallel_o2[2]} precise traps and {parallel_o2[3]} parallel-route programs with actual IR dispatch. '
              'The independently installed accepted v1.0 direct and current direct, serial-all and 32-worker-all modes preserve '
              'exact output and diagnostic; dependence, alias and other refusals remain serial. '
              '[Raw outcomes and LLVM](verification/parallel-o2-composed.json.gz) · '
              '[Installed provenance](verification/ubuntu-20261231-parallel-o2-provenance.json).', '',
              f'The [O2 race verifier](../scripts/verify_parallel_o2_race.py) checks {parallel_o2_race[0]} eligible nontrapping '
              f'callback shapes through {parallel_o2_race[1]} actual Clang TSan runs. Both normal and injected second-create '
              'failure return the exact baseline result; normal setup joins all 31 created workers, partial setup joins one '
              'and selects synchronous fallback. In successive dispatch cases the first/second/first callback identity and '
              'team reuse are observed, and both callback bodies contain TSan memory instrumentation. '
              'No diagnostic was reported in these runs. This is not proof of general race freedom or speedup. '
              '[Raw instrumented IR and lifecycle output](verification/parallel-o2-race.json.gz). No new unique source identities '
              'or benchmark workloads are counted.']
    recursive = validate_recursive(
        json.loads(gzip.decompress((METRICS/'verification/parallel-recursive.json.gz').read_bytes())),
        ROOT, (METRICS/'verification/release-detail.log').read_text())
    recursive_race = validate_recursive_race(
        json.loads(gzip.decompress((METRICS/'verification/parallel-recursive-race.json.gz').read_bytes())), ROOT)
    lines += ['', '### Recursive frame ownership and worker reuse', '',
              f'The [recursive source generator](../tests/parallel_recursive.py) exercises {recursive[0]} distinct '
              f'programs in {recursive[1]} independently installed native observations at O2 and O3, including '
              f'{recursive[2]} precise traps and {recursive[3]} parallel-route programs with outlined callbacks. '
              'Stack and heap frame-local arrays, a tail extent, alias refusal, zero depth and output before the innermost '
              'trap are compared to the accepted direct compiler and an independent exact oracle. '
              '[Raw native results and LLVM](verification/parallel-recursive.json.gz).', '',
              f'The [recursive race verifier](../scripts/verify_parallel_recursive_race.py) observes {recursive_race[0]} '
              f'eligible source/level pairs and {recursive_race[1]} normal and partial-startup-fallback TSan runs. '
              'The test-only wrapper identifies callbacks by first appearance and checks the same team, extent and size; '
              'AAABBB (three frames) and AAAABBBB (four frames) distinguish descent from unwind, and the repeated-alias '
              'case retains only the legal callback. Instrumented loads/stores and the exact independent output passed, '
              'with no reported races. This bounded evidence is not general race freedom, throughput or worker occupancy. '
              '[Raw instrumented IR and lifecycle](verification/parallel-recursive-race.json.gz).']
    inspection = validate_inspection(json.loads(gzip.decompress(
        (METRICS/'verification/parallel-inspection-native.json.gz').read_bytes())), ROOT)
    lines += ['', '### Scalar-pass-selected legality inspection', '',
              'The read-only inspector reports the verified graph before or after explicitly selected scalar passes, '
              'without creating native output or enabling scheduling. The editable [bound example](../examples/inspection/parallel_bound.ax) '
              'demonstrates the observed variable-limit obstacle, the proven bound after cprop, alias refusal and checked trap. '
              f'An independent [native comparison](verification/parallel-inspection-native.json.gz) retained {inspection[0]} '
              f'accepted reference observations and {inspection[1]} previous/candidate pairs, including {inspection[2]} exact '
              'trap observations across the paired sides. LLVM, assembly and executable digests matched for every pair. '
              'This verifies the sampled native paths, not a proof of all inputs. '
              '[Separate build provenance](verification/ubuntu-20261231-parallel-inspection-provenance.json) · '
              '[clean workflow](verification/ubuntu-20261231-inspection-clean-quickstart.log.gz).']
    viewer_parallel = validate_parallel_viewer(read('verification/parallel-viewer-red.json'),
                                              read('verification/parallel-viewer-green.json'), ROOT)
    validate_clean_parallel_viewer(read('verification/parallel-viewer-clean-browser.json'),
                                  read('verification/parallel-viewer-green.json'),
                                  read('verification/playground-slp-clean-20261231-parallel-viewer.json'))
    validate_clean_parallel_viewer(read('verification/parallel-viewer-revalidated-20270101.json'),
                                  read('verification/parallel-viewer-green.json'),
                                  read('verification/playground-slp-clean-20261231-parallel-viewer.json'))
    lines += ['', '### Local viewer proof inspection', '',
              'The [real browser baseline](verification/parallel-viewer-red.json) observed a disabled scalar-pass '
              'selector and the original refusal. The [fixed browser record](verification/parallel-viewer-green.json) '
              f'compares {viewer_parallel[0]} prior raw observation and {viewer_parallel[1]} fixed observations on '
              'the same compiler and browser: raw refusal, proven bound, same-array refusal and unsafe bound refusal. '
              'Irrelevant LLVM controls remained disabled, the narrow viewport and check-mode switch worked, '
              'and no browser error or external request was observed. The actual HTTP regression failed before '
              'the change and passed afterwards, and the [real adapter suite](verification/ubuntu-20261231-viewer-parallel-adapter-full.log) '
              'passed. [Local-only workflow](../docs/PLAYGROUND.md#parallel-proof-inspection-after-scalar-passes). '
              'A [fresh test-disabled compiler browser run](verification/parallel-viewer-clean-browser.json) repeated all four '
              'exact observations with the clean workflow compiler digest. An independent '
              '[January 1 rerun](verification/parallel-viewer-revalidated-20270101.json) on the same clean binary '
              'and browser matched the four observations again. No native execution endpoint, deployment or adoption claim.']
    lines += ['', '## Matched repeated SAXPY boundary workloads', '',
              f'The [original December 19 exploratory cohort](verification/boundary-bench.json) adds {len(boundary)} distinct '
              f'repeated f64 SAXPY workloads to the {len(rows)} historical cases. These are separate from '
              'the original single-call timings. Each shape is run with the accepted compiler for '
              'correctness, then with six modes in rotated order, one warmup and seven measured samples '
              'per mode on a single pinned logical CPU. The full signed output of every process is '
              'compared byte-for-byte with an integer oracle. '
              f'{sum(r <= 1.3 for r in boundary_ratios)} of {len(boundary)} new unchecked direct medians '
              f'met the 1.3× C++ target (range {min(boundary_ratios):.3f}–{max(boundary_ratios):.3f}×). '
              'Initialization, allocation and output printing are outside kernel timing; process timing '
              'includes them. NumPy uses a preallocated temporary and two array passes. '
              'The shared-host observations include regressions; the experiment does not isolate cache '
              'misses, allocation latency or the effect of any individual optimization. '
              '[Method and reproduction](../bench/README.md#matched-repeated-saxpy-boundary-workloads).',
              '', 'Kernel median in microseconds for all repetitions (min–max in parentheses). '
              'Individual kernel and process samples, flags, output digests and toolchain are archived.',
              '', '|Length|Repeats|C++|Axiom checked|Axiom unchecked|Graph unchecked|Python|NumPy|Direct/C++|',
              '|---:|---:|---:|---:|---:|---:|---:|---:|---:|']
    for row, ratio in zip(boundary, boundary_ratios):
        cells = [f"{v['median']:.3f} ({v['low']:.3f}–{v['high']:.3f})"
                 for v in row['times'].values()]
        lines.append(f"|{row['n']}|{row['repeats']}|" + '|'.join(cells) + f'|{ratio:.3f}×|')
    lines += ['', '## Full-protocol SAXPY boundary remeasurement', '',
              'The [separate Hyperfine archive](verification/boundary-hyperfine.json) remeasures the same 15 inputs and six modes. Each mode has one warmup and ten measured runs, with mode order rotated by shape and complete visible host metadata. All 990 full outputs (90 warmups, 900 measured) and 15 accepted-reference outputs matched the independent oracle. All 60 native binary hashes matched the earlier paired cohort. The earlier measurements remain exploratory; their history is not rewritten and no shapes are added twice.',
              f'{sum(r <= 1.3 for r in full_boundary_ratios)} of {len(full_boundary)} unchecked direct kernel medians met 1.3× C++ (range {min(full_boundary_ratios):.3f}–{max(full_boundary_ratios):.3f}×). The shared host, grouped samples and tiny kernels do not establish hardware causality.',
              '', '|Length|Direct/C++|Checked/C++|Graph/C++|Python/direct|NumPy/direct|',
              '|---:|---:|---:|---:|---:|---:|']
    for row,ratio in zip(full_boundary,full_boundary_ratios):
        m={k:v['median'] for k,v in row['times'].items()}
        lines.append(f"|{row['n']}|{ratio:.3f}×|{m['direct-checked']/m['cpp']:.3f}×|{m['graph-unchecked']/m['cpp']:.3f}×|{m['python']/m['direct-unchecked']:.3f}×|{m['numpy']/m['direct-unchecked']:.3f}×|")
    lines += ['', 'Kernel times in microseconds; wrapper-inclusive process times in milliseconds. Raw samples are retained separately.',
              '', '|Length|Mode|Kernel median|Kernel min|Kernel SD|Process median|Process min|Process SD|',
              '|---:|---|---:|---:|---:|---:|---:|---:|']
    for row in full_boundary:
        for mode,stats in row['times'].items():
            lines.append(f"|{row['n']}|{mode}|{stats['median']*1e6:.4f}|{stats['low']*1e6:.4f}|{stats['stddev']*1e6:.4f}|{stats['process_ms']:.4f}|{stats['process_min_ms']:.4f}|{stats['process_stddev_ms']:.4f}|")
    lines += ['', '[Method and replay](../bench/README.md#full-protocol-saxpy-boundary-remeasurement).']
    unroll_record = read('verification/unroll-bench.json')
    unroll, codegen = validate_unroll(unroll_record, ROOT)
    prior_record = read('verification/boundary-bench.json')
    for prior, current in zip(prior_record['cases'], unroll_record['cases']):
        require(prior['n'] == current['n'] and
                prior['binaries']['direct-unchecked'] == current['binaries']['direct'] and
                prior['binaries']['graph-unchecked'] == current['binaries']['default'],
                'unroll study changed an established default executable')
    lines += ['', '## Explicit LLVM unroll scheduling experiment', '',
              'The [paired trials and raw emitted IR/assembly](verification/unroll-bench.json) repeat the '
              'same 15 boundary workloads, rather than adding distinct cases. All '
              '600 process outputs (75 warmups, 525 measured) matched the independent oracle. '
              'The alternatives disable LLVM’s ordinary pipeline unrolling; late additionally runs '
              'LLVM’s unroll pass after the default pipeline. These are LLVM scheduling experiments, '
              'not handwritten Axiom optimization passes. The default paths are unchanged. '
              'Results are highly shape-dependent; neither policy is an automatic profitability rule.',
              '', '|Length|Direct/C++|Default graph/C++|None/default|Late/default|Late/C++|',
              '|---:|---:|---:|---:|---:|---:|']
    for row in unroll:
        t = {mode: v['median'] for mode, v in row['times'].items()}
        ratios = (t['direct']/t['cpp'], t['default']/t['cpp'], t['none']/t['default'],
                  t['late']/t['default'], t['late']/t['cpp'])
        lines.append(f"|{row['n']}|" + '|'.join(f'{v:.3f}×' for v in ratios) + '|')
    lines += ['', 'Static add instructions between the timer calls at n=32 (not dynamic counts):',
              '', '|Mode|Scalar adds|Packed adds|', '|---|---:|---:|']
    for mode, counts in codegen.items():
        lines.append(f"|{mode}|{counts['scalar']}|{counts['packed']}|")
    lines += ['', 'Packed instructions alone are not evidence of speedup. Raw timings, ranges, '
              'full-output digests and assembly are retained; the shared host and small timing intervals '
              'limit inference. [Reproduction](../bench/README.md#explicit-llvm-unroll-scheduling).']
    storage_record = read('verification/storage-bench.json')
    storage, storage_counts = validate_storage(storage_record, ROOT)
    for prior, current in zip(unroll_record['cases'], storage_record['cases']):
        require(prior['n'] == current['n'] and all(
            prior['binaries'][a] == current['artifacts'][b]['binary_sha256']
            for a,b in (('cpp','cpp-vector'),('direct','direct'),('default','graph'),('late','late'))),
            'storage control changed a repeated executable')
    lines += ['', '## C++ container control and executable code size', '',
              'The [storage-control archive](verification/storage-bench.json) repeats the same 15 workloads '
              'with automatic-duration C++ array objects as a control against C++ vectors. All 600 full-output '
              'checks passed (75 warmups, 525 measured) and all 60 repeated executable hashes matched the '
              'preceding study. Both C++ variants are compiled with the same flags, with setup/output outside '
              'the timer. The optimizer may remove or transform automatic storage, so source-level container '
              'choice does not prove the physical allocation or isolate its causal effect. No new distinct '
              'benchmark cases are counted.', '',
              '|Length|C++ array/vector|Direct/vector|Default graph/vector|Late/vector|',
              '|---:|---:|---:|---:|---:|']
    for row in storage:
        med = {m:v['median'] for m,v in row['times'].items()}
        lines.append(f"|{row['n']}|" + '|'.join(f"{med[m]/med['cpp-vector']:.3f}×" for m in
                     ('cpp-array','direct','graph','late')) + '|')
    lines += ['', 'Whole executable .text section size (bytes), not hot-loop dynamic instruction counts:', '',
              '|Length|C++ vector|C++ array|Direct|Default graph|Late|',
              '|---:|---:|---:|---:|---:|---:|']
    for row in storage:
        lines.append(f"|{row['n']}|" + '|'.join(str(v) for v in row['sizes'].values()) + '|')
    lines += ['', 'Static adds between timer calls at n=32, independently recomputed from archived assembly:', '',
              '|Mode|Scalar|Packed|', '|---|---:|---:|']
    for mode, counts in storage_counts.items():
        lines.append(f"|{mode}|{counts['scalar']}|{counts['packed']}|")
    lines += ['', 'The C++ array and vector medians are similar around 31–33 even though the default graph '
              'is slower. The packed form persists in both C++ variants. Smaller code in a large workload '
              'does not imply faster execution. These shared-host results constrain but do not establish '
              'a causal explanation or a profitability heuristic. '
              '[Reproduction](../bench/README.md#c-container-control-and-executable-code-size).']
    slp_record = read('verification/slp-bench.json')
    slp, slp_counts = validate_slp(slp_record, ROOT)
    for prior, current in zip(unroll_record['cases'], slp_record['cases']):
        require(prior['n'] == current['n'] and all(prior['binaries'][mode] == current['binaries'][mode]
                                                  for mode in ('cpp','default','late')),
                'SLP study changed a reference executable')
    lines += ['', '## Explicit LLVM SLP comparison', '',
              'The [SLP archive](verification/slp-bench.json) repeats the 15 boundary cases with the '
              'default C++ and graph executables, the explicit late unroll alternative, and SLP off/on '
              'under the default and late schedules. All 45 repeated reference executable hashes matched '
              'the prior study. All 600 observations checked every output element (75 warmups, 525 measured). '
              'SLP uses LLVM’s existing superword-level parallelism pass, not an Axiom-written pass. '
              'No new benchmark workload is counted.', '',
              '|Length|Default graph / C++|SLP / default graph|Late / default graph|SLP + late / default graph|',
              '|---:|---:|---:|---:|---:|']
    for row in slp:
        med = {m:v['median'] for m,v in row['times'].items()}
        ratios = [med['default']/med['cpp'], *(med[m]/med['default'] for m in ('slp','late','slp-late'))]
        lines.append(f"|{row['n']}|" + '|'.join(f'{ratio:.3f}×' for ratio in ratios) + '|')
    lines += ['', 'Static add instructions between timer calls at n=32:', '',
              '|Mode|Scalar|Packed|', '|---|---:|---:|']
    for mode, counts in slp_counts.items():
        lines.append(f"|{mode}|{counts['scalar']}|{counts['packed']}|")
    lines += ['', 'The new switch remains experimental; the interaction with loop unrolling and the '
              'different shapes can be unfavorable. Shared-host results do not establish a general '
              'profitability rule. [Reproduction](../bench/README.md#explicit-llvm-slp-comparison).']
    fp_count,fp_observations=validate_matvec_fp(read('verification/matvec-fp.json'))
    lines += ['', '## Ordered rectangular floating-point correctness', '',
              f'{fp_count} distinct generated input texts across row and column loop orders, {fp_observations} native observations including the accepted compiler. Direct and graph code, baseline/native targets, explicit SLP and alternate unroll schedules were matched against an independent sequential binary64 model. Output is compared exactly (including zero sign); NaN sign and payload are not asserted. No timings are recorded.',
              'The single-column case distinguishes a fused multiply-add from separately rounded arithmetic. Other cases exercise cancellation, odd strides, infinities and NaNs. The test compiles a deliberately reversed reduction and requires the oracle to reject its result.',
              '[Raw outputs](verification/matvec-fp.json) · [Test](../tests/ir_matvec_fp.py) · [Archive checks](../tests/matvec_fp_checks.py).']
    lines += ['', '## Rectangular matrix-vector accumulation', '',
              f'The [rectangular cohort](verification/matvec-bench.json) adds {len(matvec)} distinct '
              'matrix-vector workloads. C++ and Axiom row and column loop orders use the same '
              'row-major storage and preserve increasing k operation order per output. The Python '
              'scalar follows the row order, while NumPy uses its library matmul then adds the dot '
              'to y, equivalent for these exact bounded integer-valued f64 inputs only. '
              'This library comparison is not a claim of general floating-point equivalence. '
              'Every output element matched the independent integer oracle, with one accepted-reference '
              'run and one warmup plus ten Hyperfine measured runs per mode per shape. '
              'All nine direct binaries matched the accepted compiler. The final record captures CPU model, logical/available CPUs, visible RAM, SIMD, OS and LLVM version; process timings include the common capture wrapper.', '',
              f'Across the original and extended suites there are {len(rows)+len(boundary)+len(matvec)+len(dot)+len(stencil)} comparable distinct workloads, all now represented by ten-run Hyperfine cohorts. The earlier {len(boundary)} seven-round SAXPY paired trials are preserved as historical exploratory measurements and are not additional workloads. No historical host metadata was backfilled.', '',
              f'{sum(r <= 1.3 for r in matvec_ratios)} of {len(matvec)} direct unchecked row medians '
              f'met the 1.3× C++ row target. Ratios compare within the exact same shape and trial cohort. '
              'Row and column loop orders are alternate implementations of each case, not additional cases.', '',
              '|Rows×cols|Direct row / C++ row|Graph checked row / C++ row|Graph row / C++ row|SLP row / graph row|',
              '|---|---:|---:|---:|---:|']
    for row in matvec:
        med = {m:v['median'] for m,v in row['times'].items()}
        ratios = [med[m]/med['cpp-row'] for m in ('direct-row','graph-row-checked','graph-row')]+[med['graph-row-slp']/med['graph-row']]
        lines.append(f"|{row['rows']}×{row['cols']}|" + '|'.join(f'{v:.3f}×' for v in ratios) + '|')
    lines += ['', '|Rows×cols|C++ column / row|Graph column / row|SLP column / graph column|Graph checked column / C++ column|Python / C++ row|NumPy / C++ row|',
              '|---|---:|---:|---:|---:|---:|---:|']
    for row in matvec:
        med = {m:v['median'] for m,v in row['times'].items()}
        ratios = [med[a]/med[b] for a,b in (('cpp-column','cpp-row'),('graph-column','graph-row'),
                  ('graph-column-slp','graph-column'),('graph-column-checked','cpp-column'),
                  ('python','cpp-row'),('numpy','cpp-row'))]
        lines.append(f"|{row['rows']}×{row['cols']}|" + '|'.join(f'{v:.3f}×' for v in ratios) + '|')
    lines += ['', 'Kernel and complete-process dispersion (ms). Each cell is median / sample stddev / minimum.', '',
              '|Rows×cols|Mode|Kernel|Process (Hyperfine)|', '|---|---|---:|---:|']
    for row in matvec:
        for mode,t in row['times'].items():
            kernel = ' / '.join(f"{t[key]*1e3:.6f}" for key in ('median','stddev','low'))
            process = ' / '.join(f"{t[key]:.6f}" for key in ('process_ms','process_stddev_ms','process_min_ms'))
            lines.append(f"|{row['rows']}×{row['cols']}|{mode}|{kernel}|{process}|")
    lines += ['', 'Initialization and full output are outside the kernel timer. All raw '
              'warmups, measured samples, process times, flags, oracle hashes and compiler '
              'identities are retained; loop order and SLP remain experimental alternatives, '
              'not an automatic policy. Shared-host data include short timer intervals. '
              '[Reproduction](../bench/README.md#rectangular-matrix-vector-accumulation).']
    lines += ['', '## Repeated ordered dot products', '',
              f'The [dot cohort](verification/dot-bench.json) adds {len(dot)} distinct vector lengths, '
              f'{dot_observations} full outputs including warmups and {len(dot)} accepted-reference executions. '
              'One input changes before each reduction. The independent integer oracle uses the analytic '
              'change in the dot contribution and compares the accumulated total and every final input element. '
              'The bound on all partial sums ensures exact binary64 arithmetic for these cases; NumPy is '
              'comparable on this integer-valued input range only. '
              f'{dot_binary_matches} of {len(dot)} direct unchecked native binaries matched the accepted reference bytes. '
              'Initialization and printing are outside the kernel timer; input updates and repeated reductions are inside. '
              'The same ten-run Hyperfine protocol, host metadata and pinned core apply. '
              f'{sum(r <= 1.3 for r in dot_ratios)} of {len(dot)} direct unchecked medians met the 1.3× C++ target.', '',
              '|Length|Direct / C++|Graph / C++|SLP / graph|No unroll / graph|Late unroll / graph|',
              '|---:|---:|---:|---:|---:|---:|']
    for row in dot:
        times = {m:t['median'] for m,t in row['times'].items()}
        ratios = [times['direct-unchecked']/times['cpp'],times['graph-unchecked']/times['cpp'],
                  *(times[m]/times['graph-unchecked'] for m in ('graph-slp','graph-none','graph-late'))]
        lines.append(f"|{row['n']}|" + '|'.join(f'{v:.3f}×' for v in ratios) + '|')
    lines += ['', 'Kernel and complete-process dispersion (ms). Each cell is median / sample stddev / minimum.', '',
              '|Length|Mode|Kernel|Process (Hyperfine)|', '|---:|---|---:|---:|']
    for row in dot:
        for mode,t in row['times'].items():
            kernel = ' / '.join(f"{t[key]*1e3:.6f}" for key in ('median','stddev','low'))
            process = ' / '.join(f"{t[key]:.6f}" for key in ('process_ms','process_stddev_ms','process_min_ms'))
            lines.append(f"|{row['n']}|{mode}|{kernel}|{process}|")
    lines += ['', 'Static arithmetic instructions between the timer calls for lengths 32 and 33. '
              'These are code-shape counts, not executed instruction counts.', '',
              '|Length|Mode|Scalar adds|Packed adds|Scalar multiplies|Packed multiplies|',
              '|---:|---|---:|---:|---:|---:|']
    for row in dot_codegen:
        lines.append(f"|{row['n']}|{row['mode']}|{row['scalar_add']}|{row['packed_add']}|{row['scalar_mul']}|{row['packed_mul']}|")
    lines += ['', '[Raw assembly](verification/dot-codegen.json).']
    lines += ['', 'These shared-host measurements compare specific implementations and input shapes, with short '
              'kernel intervals, process overhead and possible host noise. They do not justify automatic enabling '
              'of a graph scheduling option. [Reproduction](../bench/README.md#repeated-ordered-dot-products).']
    lines += ['', '## Repeated five-point stencils', '',
              f'The [stencil cohort](verification/stencil-bench.json) adds {len(stencil)} distinct interior widths '
              f'with {STENCIL_HEIGHT} interior rows, {stencil_observations} full outputs including warmups, '
              f'and {len(stencil)} accepted-reference executions. Physical extents include a one-cell fixed halo. '
              'The ten double-buffered steps use the existing weighted stencil (center 4, each neighbor 1, divide by 8). '
              'The independent exact integer recurrence tracks numerators over powers of eight and checks every final '
              'cell, including fixed nonzero boundaries. The binary64 bound covers every product, partial sum and '
              'scaled output. C++, scalar Python and NumPy compute the same dyadic operation; NumPy is not a general '
              'reference for arbitrary floating-point inputs. Initialization and complete-output printing are outside '
              'the kernel timer, but included in the process measurement. '
              f'{stencil_binary_matches} of {len(stencil)} direct unchecked binaries match the accepted reference bytes. '
              f'{sum(r <= 1.3 for r in stencil_ratios)} of {len(stencil)} direct unchecked kernel medians met the 1.3× C++ target.', '',
              '|Interior width|Direct / C++|Graph / C++|SLP / graph|No unroll / graph|Late unroll / graph|',
              '|---:|---:|---:|---:|---:|---:|']
    for row in stencil:
        t={m:v['median'] for m,v in row['times'].items()}
        ratios=[t['direct-unchecked']/t['cpp'],t['graph-unchecked']/t['cpp'],
                *(t[m]/t['graph-unchecked'] for m in ('graph-slp','graph-none','graph-late'))]
        lines.append(f"|{row['n']}|" + '|'.join(f'{r:.3f}×' for r in ratios) + '|')
    lines += ['', 'Kernel and complete-process dispersion (ms). Each cell is median / sample stddev / minimum.', '',
              '|Interior width|Mode|Kernel|Process (Hyperfine)|', '|---:|---|---:|---:|']
    for row in stencil:
        for mode,t in row['times'].items():
            kernel = ' / '.join(f"{t[key]*1e3:.6f}" for key in ('median','stddev','low'))
            process = ' / '.join(f"{t[key]:.6f}" for key in ('process_ms','process_stddev_ms','process_min_ms'))
            lines.append(f"|{row['n']}|{mode}|{kernel}|{process}|")
    lines += ['', 'Static code shape for the two captured widths: the outlined step body when called, otherwise '
              'the timed inlined window. Counts are static instructions, not dynamic executed operations.', '',
              '|Interior width|Mode|Static step calls in caller|Body instructions|Gather|Scatter|Packed adds|Packed multiplies|',
              '|---:|---|---:|---:|---:|---:|---:|---:|']
    for row in stencil_codegen:
        lines.append(f"|{row['n']}|{row['mode']}|{row['outlined_step_calls']}|{row['static_instructions']}|"
                     f"{row['gather']}|{row['scatter']}|{row['packed_add']}|{row['packed_mul']}|")
    lines += ['', '[Raw assembly](verification/stencil-codegen.json).']
    lines += ['', 'Actual allocation placement can differ by language and size; output formatting affects process times, '
              'especially for wide fields. These are shared-host, pinned-core measurements of specific shapes and '
              'implementation choices, not hardware-cache measurements or a general profitability policy. '
              '[Reproduction](../bench/README.md#repeated-five-point-stencils).']
    stencil_fp_count,stencil_fp_observations=validate_stencil_fp(read('verification/stencil-fp.json'),ROOT)
    lines += ['', '## Precision-sensitive stencil differential checks', '',
              f'{stencil_fp_count} distinct generated cases checked all cells after each stencil step, '
              f'with {stencil_fp_observations} native observations (including the accepted O0 reference). '
              'The ordered binary64 oracle includes cancellation, signed zeros, subnormal values, infinities and NaN '
              'classification, as well as nonmultiple interior widths. NaN sign and payload are not asserted. '
              'A deliberately reordered compiled stencil is rejected by the oracle. The cases cover direct and '
              'typed graph paths, checked/unchecked operation and explicit unroll/SLP policies. They are correctness '
              'checks and are not extra benchmark shapes or proof of automatic scheduling profitability.', '',
              '[Raw outputs](verification/stencil-fp.json) · [Test](../tests/ir_stencil_fp.py) · '
              '[Archive checks](../tests/stencil_fp_checks.py).']
    saxpy_record = read('verification/saxpy-runtime-control.json')
    saxpy_control, saxpy_code = validate_saxpy_runtime(
        saxpy_record,
        json.loads(gzip.decompress((METRICS/'verification/saxpy-runtime-codegen.json.gz').read_bytes())),ROOT)
    control_shapes=len(saxpy_control['constant'])
    protocol=saxpy_record['cohorts']['constant']
    observations=sum(len(row['times'])*(protocol['rounds']+protocol['warmups'])
                     for cohort in saxpy_control.values() for row in cohort)
    variants=sum(len(rows) for rows in saxpy_control.values())
    lines += ['', '## SAXPY initialization sensitivity control', '',
              f'The [paired archive](verification/saxpy-runtime-control.json) repeats {control_shapes} existing SAXPY shapes '
              f'with constant and runtime-dependent initialization, six native modes, one warmup and ten measured samples '
              f'per mode ({observations} full-output checks plus {variants} accepted-reference runs). The '
              'runtime variant reads a monotonic clock before timing and adds an optimizer-opaque bias to the input pattern. '
              'The printed bias must be zero for every observation, so both observed variants have identical numerical '
              'inputs and expected outputs on the supported Linux host. The extra clock read and marker are outside the '
              'kernel timer. This is a control, not general runtime input support or a new distinct workload. '
              'All direct/reference executable pairs also matched exactly.', '',
              '|Length|Initialization|C++ median (µs)|Direct/C++|Graph/C++|SLP/C++|Late/C++|SLP+late/C++|',
              '|---:|---|---:|---:|---:|---:|---:|---:|']
    for constant,runtime in zip(saxpy_control['constant'],saxpy_control['runtime']):
        for variant,row in [('constant',constant),('runtime',runtime)]:
            t=row['times'];cpp=t['cpp']['median']
            ratios=[t[m]['median']/cpp for m in ('direct-unchecked','graph','slp','late','slp-late')]
            lines.append(f"|{row['n']}|{variant}|{cpp*1e6:.3f}|"+'|'.join(f'{r:.3f}×' for r in ratios)+'|')
    lines += ['', 'Static LLVM IR operations in the textual window between the two timed clock calls. '
              'These counts do not measure dynamic execution; code layout, loop unrolling and vector width differ. '
              'The [compressed raw LLVM IR, assembly and remarks](verification/saxpy-runtime-codegen.json.gz) retain '
              'the original evidence for both selected widths.', '',
              '|Length|Initialization|Mode|Scalar fadd|Vector fadd|Sum of vector fadd lanes|Vector loads|Vector stores|',
              '|---:|---|---|---:|---:|---:|---:|---:|']
    for r in saxpy_code:
        lines.append(f"|{r['n']}|{r['variant']}|{r['mode']}|{r['scalar_fadd']}|{r['vector_fadd']}|"
                     f"{r['vector_fadd_lanes']}|{r['vector_loads']}|{r['vector_stores']}|")
    lines += ['', 'In particular, constant-folding sensitivity does not imply an input-dependent profitability rule. '
              'Grouped shared-host samples and extremely short kernels limit causal conclusions; the runtime guard '
              'only varies compile-time knowledge, not the observed input values. '
              '[Reproduction](../bench/README.md#saxpy-initialization-sensitivity-control) · '
              '[Archive checks](../tests/saxpy_runtime_checks.py).']
    remark_modes, remark_comparisons, remark_levels = validate_remarks(
        json.loads((METRICS / 'verification/remarks-locations.json').read_text()), ROOT)
    lines += ['', '## Source-located optimization remarks', '',
              f'{remark_modes} focused modes (including an outlined worker), '
              f'{remark_comparisons} baseline/candidate corpus comparisons, and '
              f'{remark_levels} optimization-level comparisons were checked. '
              'The focused SAXPY modes compare LLVM IR, assembly and native binary bytes with '
              'remarks disabled/enabled and independently verify output. The worker case '
              'compares LLVM IR and executes the generated callback. Corpus comparisons '
              'verify identical emitted LLVM IR; level comparisons verify identical LLVM IR '
              'with remarks off/on at O0–O3. A real pre-change compiler failed on the missing '
              'initialization-loop anchor. Temporary line metadata is stripped before emission. '
              'A source-unavailable remark is not an invented location. No new workload or '
              'timing result is inferred. [Raw record](verification/remarks-locations.json) · '
              '[Artifact test](../tests/remarks_locations.py) · '
              '[Archive checks](../tests/remarks_evidence_checks.py).']
    located_saxpy = validate_saxpy_locations(
        json.loads(gzip.decompress((METRICS / 'verification/saxpy-source-locations.json.gz').read_bytes())), ROOT)
    lines += ['', '## Locating the short SAXPY regression', '',
              f'{len(located_saxpy)} source-located observations replay the exact previously timed native binaries '
              'for lengths 31–33, both input-knowledge variants and five Axiom native modes. '
              'The baseline compiler and runtime archive were matched; every baseline and current '
              'executable matched its archived timed executable byte-for-byte, the current plain and '
              'remarks artifacts matched, and every numerical output matched the independent oracle. '
              'No new timing or distinct workload identities are claimed. The loop-vectorizer reports '
              'initialization vectorization separately from the kernel’s ordered-floating-point diagnostic; '
              'SLP remarks may lack locations. Late unrolling reports kernel vectorization. '
              'Whole-module instruction counts are static, not a dynamic execution cost. The older '
              'text window between timer calls misses some late-unroll blocks at lengths 31 and 33. '
              'A separate compiler/runtime build with GCC had different linked binaries despite matching '
              'assembly in the 32-element cases; those were not treated as the timed cohort. '
              'The matched Clang build retains the baseline runtime identity.', '',
              '|Length|Initialization|Mode|Whole IR scalar fadd|Whole IR vector fadd|Text-window scalar fadd|Text-window vector fadd|',
              '|---:|---|---|---:|---:|---:|---:|']
    for row in located_saxpy:
        if row['mode'] not in ('graph','slp','late'):
            continue
        w,t=row['whole_module_counts'],row['static_counts']
        lines.append(f"|{row['n']}|{row['variant']}|{row['mode']}|{w['scalar_fadd']}|{w['vector_fadd']}|"
                     f"{t['scalar_fadd']}|{t['vector_fadd']}|")
    lines += ['', 'The residual scalar operations at length 31 accompany the earlier SLP slowdown, '
              'but a static shape is not causal evidence. The exact historical timing binaries permit '
              'a controlled interpretation of the code-shape record, not an automatic profitability rule. '
              '[Matched raw record](verification/saxpy-source-locations.json.gz) · '
              '[Reproduction](../bench/README.md#locate-the-short-saxpy-regression) · '
              '[Archive checks](../tests/saxpy_location_checks.py).']
    padding = validate_saxpy_padding(
        json.loads(gzip.decompress((METRICS / 'verification/saxpy-padding-control.json.gz').read_bytes())), ROOT)
    lines += ['', '## Physical padding sensitivity at logical SAXPY length 31', '',
              'The existing length-31 workload holds logical outputs and repeats fixed. Compact storage '
              'has 31 elements/updates, larger storage has 32 elements/31 updates, and the active arm has '
              '32 elements/updates. The extra lane starts at a finite nonzero sentinel and receives the '
              'checked runtime bias (zero on this host). All 24 configurations have ten measured native '
              'process samples and one warmup, and all six sources were independently run through the '
              'accepted direct compiler. Every logical value, sentinel and bias is checked. '
              'These are interleaved pinned-core sensitivity samples, not additional Hyperfine workload '
              'identities. Wall time includes process launch and capture. LLVM counts cover the entire '
              'module and are not executed instruction counts.', '',
              '|Initialization|Arm|Route|Kernel median µs|Kernel min–max µs|Process median ms|Static scalar fadds|Static vector fadds (widths)|',
              '|---|---|---|---:|---:|---:|---:|---|']
    for (variant, arm, mode), row in padding.items():
        counts = row['counts']
        widths = counts['vector_widths']
        width_text = ', '.join(str(w) for w in sorted(set(widths))) or 'none'
        lines.append(f"|{variant}|{arm}|{mode}|{row['kernel_median']*1e6:.3f}|"
                     f"{row['kernel_min']*1e6:.3f}–{row['kernel_max']*1e6:.3f}|"
                     f"{row['wall_median_ns']/1e6:.3f}|{counts['scalar_fadd']}|{len(widths)} ({width_text})|")
    lines += ['', 'The source-level control is not a general legality or profitability rule: '
              'the additional active lane changes physical work, and arbitrary input values, signed zeros, '
              'aliases and bounds can make a transformation invalid. Large outliers remain in the raw '
              'samples. The Axiom compiler’s default is unchanged. '
              '[Raw evidence](verification/saxpy-padding-control.json.gz) · '
              '[Protocol](../bench/README.md#logical-length-31-with-a-physical-padding-lane) · '
              '[Archive checks](../tests/saxpy_padding_checks.py).']
    stores = validate_saxpy_stores(
        json.loads(gzip.decompress((METRICS / 'verification/saxpy-redundant-store.json.gz').read_bytes())), ROOT)
    lines += ['', '## Same-value initialization store control', '',
              'Eight generated programs repeat neither, either, or both known same-value local array writes '
              'after uniform physical length-32 initialization. Both constant and runtime initialization '
              'use the same full logical oracle, including the natural final guard and checked zero bias. '
              'All 48 complete outputs (accepted direct and five current routes per program) passed. '
              'The typed graph retains each explicit store before and after the scalar passes, and '
              'checked O0 LLVM retains the corresponding explicit element addresses. This record includes '
              'no new timing comparison or workload identities; counts are static, whole-module LLVM IR.', '',
              '|Initialization|Repeat a|Repeat b|Route|Array stores in graph|Explicit index-31 addresses|Scalar fadds|Vector fadds (widths)|',
              '|---|---|---|---|---:|---:|---:|---|']
    for row in stores:
        if row['mode'] not in ('slp','late','slp-late'):
            continue
        widths = row['vector_widths']
        width_text = ', '.join(str(w) for w in sorted(set(widths))) or 'none'
        lines.append(f"|{row['variant']}|{row['a_store']}|{row['b_store']}|{row['mode']}|"
                     f"{row['array_stores']}|{row['explicit_o0_gep']}|{row['scalar_fadd']}|{len(widths)} ({width_text})|")
    lines += ['', 'These source-controlled writes are redundant only under the explicit local initialization '
              'and bounds conditions. Late loop scheduling restores a different code shape, not a measured '
              'speedup. The default policy remains unchanged. '
              '[Raw evidence](verification/saxpy-redundant-store.json.gz) · '
              '[Protocol](../bench/README.md#isolate-same-value-initialization-stores) · '
              '[Archive checks](../tests/saxpy_store_checks.py).']
    rse_paths=json.loads((METRICS/'verification/array-rse-paths.json').read_text())
    rse_cases,rse_runs=validate_rse_paths(rse_paths,ROOT)
    stencil_llvm=validate_stencil_llvm(json.loads(gzip.decompress(
        (METRICS/'verification/stencil-rse-llvm.json.gz').read_bytes())),rse_paths,ROOT)
    lines += ['', '## Stencil initialization-store LLVM shape controls', '',
              '|Source case|Optimization|Graph stores removed|Float store sites off/on|Identical LLVM IR|',
              '|---|---|---:|---|---|']
    for row in stencil_llvm:
        off,on=row['modes']
        lines.append(f"|{row['case']}|{row['level']}|{row['graph_removed']}|"
                     f"{off['float_store_sites']} / {on['float_store_sites']}|{row['identical_llvm']}|")
    lines += ['', 'Store sites are static scalar or fixed-vector double LLVM store instructions, '
              'not executed stores or timing. Each pair uses the same checked graph path and changes '
              'only the opt-in proof flag. An identical O3 IR result illustrates an optimization '
              'already achieved by LLVM; reduced store sites are not evidence of speedup. '
              '[Raw LLVM pairs](verification/stencil-rse-llvm.json.gz) · '
              '[Reproduction](../scripts/stencil_rse_shape.py).']
    stencil_shape=(METRICS/'verification/stencil-profitability-shape.json').read_bytes()
    stencil_proof=json.loads(gzip.decompress((METRICS/'verification/stencil-profitability-proof.json.gz').read_bytes()))
    stencil_timing=json.loads(gzip.decompress((METRICS/'verification/stencil-profitability-timing.json.gz').read_bytes()))
    validate_stencil_profitability_proof(stencil_shape,stencil_proof)
    timed_stencils=verify_stencil_profitability(stencil_shape,stencil_timing)
    lines += ['', '## Matched stencil initialization-proof timing (exploratory)', '',
              'One warmup and ten adjacent balanced off/on pairs per case; all cells checked against an exact integer oracle. '
              'The timer covers initialization plus six sweeps; process time includes launch and capture. '
              'Paired differences are calculated within each round and are not confidence intervals. '
              'The logical core was pinned, but shared physical-host isolation is not established. '
              'The shape archive retains all matched LLVM IR, while the proof archive retains exact graph pairs '
              'and accepted/current-direct output bodies. These are exploratory comparisons, not new Hyperfine workload identities.', '',
              '|Case|Identical binaries|Off median (µs)|On median (µs)|Off min–max (µs)|On min–max (µs)|Paired on−off median (range, µs)|Process off/on medians (ms)|',
              '|---|---|---:|---:|---:|---:|---:|---:|']
    for row in timed_stencils:
        off,on=row['modes']
        lines.append(f"|{row['case']}|{row['identical_binary_noise_control']}|"
                     f"{off['init_sweeps_median_s']*1e6:.3f}|{on['init_sweeps_median_s']*1e6:.3f}|"
                     f"{off['init_sweeps_min_s']*1e6:.3f}–{off['init_sweeps_max_s']*1e6:.3f}|"
                     f"{on['init_sweeps_min_s']*1e6:.3f}–{on['init_sweeps_max_s']*1e6:.3f}|"
                     f"{row['paired_delta']['median_s']*1e6:+.3f} "
                     f"({row['paired_delta']['min_s']*1e6:+.3f} to {row['paired_delta']['max_s']*1e6:+.3f})|"
                     f"{off['wall_median_ns']/1e6:.3f}/{on['wall_median_ns']/1e6:.3f}|")
    lines += ['', 'The observed intervals overlap, and the identical-binary control also varies. '
              'Keep the outliers and adverse process-time outcome. This record does not establish a speedup '
              'or justify changing the default proof policy. '
              '[Shape](verification/stencil-profitability-shape.json) · '
              '[Graphs and reference bodies](verification/stencil-profitability-proof.json.gz) · '
              '[Raw observations](verification/stencil-profitability-timing.json.gz).']
    rse_shape = validate_rse_shape(
        json.loads(gzip.decompress((METRICS/'verification/saxpy-array-rse.json.gz').read_bytes())),
        (METRICS/'verification/saxpy-redundant-store.json.gz').read_bytes(),ROOT)
    lines += ['', '## Opt-in same-value local array store elimination', '',
              f'{rse_cases} numerical and trapping source cases, {rse_runs} complete native comparisons '
              'across the accepted direct compiler and four current routes at O0/O3. '
              'Graph assertions check proven removals and retain all index checks. The four full-array '
              'stencil controls (widths 3, 17, 65 and 257, six sweeps each) also archive the '
              'actual before/after graph text: all 13 index-check source locations and both sweep calls '
              'are retained, and both refusal graphs remain identical. '
              'The narrow proof only recognizes a nonempty constant-bound, unit-stride '
              'single-block loop writing separate local rank-one arrays at the exact induction index, '
              'followed by an immediate uniquely reached exit. Unknown values, calls, interfering '
              'writes, aliases and different signed zeros are not treated as redundant.', '',
              f'{len(rse_shape)} native SLP observations compare the new switch off/on for the eight '
              'existing same-value store controls. Flag-off native hashes exactly match the previous '
              'cohort and all numerical outputs were independently checked. These static counts '
              'do not establish runtime speedup or add benchmark identities.', '',
              '|Initialization|Repeat a|Repeat b|RSE enabled|Proven graph stores removed|Scalar fadds|Vector fadds (widths)|',
              '|---|---|---|---|---:|---:|---|']
    for r in rse_shape:
        widths=r['vector_widths']
        width_text=', '.join(str(w) for w in sorted(set(widths))) or 'none'
        lines.append(f"|{r['variant']}|{r['a_store']}|{r['b_store']}|{r['enabled']}|{r['removed']}|"
                     f"{r['scalar_fadd']}|{len(widths)} ({width_text})|")
    lines += ['', 'The pass remains explicit and cannot be combined with experimental parallel workers. '
              'No default compiler or schedule changes. [Native evidence](verification/array-rse-paths.json) · '
              '[Shape evidence](verification/saxpy-array-rse.json.gz) · '
              '[Proof](../src/ir/array_rse.cpp) · [Counterexamples](../tests/ir_array_rse.py) · '
              '[Reproduction](../bench/README.md#explicit-array-rse-control).']
    composed_cases,composed_runs,composed_traps=validate_composed_rse(
        json.loads(gzip.decompress((METRICS/'verification/array-rse-composed.json.gz').read_bytes())),ROOT,
        (METRICS/'verification/release-detail.log').read_text())
    lines += ['', '### Complete serial graph and LLVM schedule composition', '',
              f'{composed_cases} existing source programs, {composed_runs} actual independent native observations '
              f'({composed_traps} precise traps), including the accepted v1.0 direct route, current direct and '
              'matched serial graph with all scalar/schedule options, with array RSE explicitly off/on. '
              'Typed graph proof counts and index checks matched the independent expectations with constant propagation '
              'and liveness DSE selected. Raw LLVM IR and exact output are retained; no parallel scheduling, new '
              'source identities or timing results are claimed. The current release suite also exercises every case. '
              '[Raw record](verification/array-rse-composed.json.gz) · '
              '[Installation identity](verification/ubuntu-20261230-rse-composed-provenance.json).']
    o2_cases,o2_runs,o2_traps,o2_rejections=validate_o2_composed_rse(
        json.loads(gzip.decompress((METRICS/'verification/array-rse-composed-o2.json.gz').read_bytes())),ROOT,
        (METRICS/'verification/release-detail.log').read_text())
    lines += ['', '### Serial composition at the O2 SLP boundary', '',
              f'{o2_cases} already identified programs, {o2_runs} actual independent native observations '
              f'({o2_traps} precise traps) and {o2_rejections} rejected option combinations. '
              'Accepted v1.0 and candidate direct O2 routes agree with the complete serial graph '
              'with array RSE off/on. Independent store-removal counts and exact index-check '
              'function/block/dimension/source locations matched. Both disallowed option combinations '
              'preserved an existing destination. No new source identities, performance results '
              'or parallel scheduling are claimed. '
              '[Raw record](verification/array-rse-composed-o2.json.gz) · '
              '[Build log](verification/ubuntu-20261231-rse-o2-builds.log.gz) · '
              '[Installation identity](verification/ubuntu-20261231-rse-o2-provenance.json).']
    generated_cases,classes,generated_runs=validate_generated_rse(
        json.loads(gzip.decompress((METRICS/'verification/array-rse-generated.json.gz').read_bytes())),ROOT)
    timed=validate_rse_timing(
        json.loads(gzip.decompress((METRICS/'verification/saxpy-array-rse-timing.json.gz').read_bytes())),
        (METRICS/'verification/saxpy-array-rse.json.gz').read_bytes(),ROOT)
    lines += ['', '## Array RSE generated counterexamples and paired timing', '',
              f'{generated_cases} independently generated complete source programs cover {classes} '
              f'loop/mutation classes in total, with {generated_runs} complete accepted/current '
              'native comparisons and graph proof checks. The selected test inventory counts source '
              'programs, not individual functions, route reruns or fuzz executions. '
              '[Generated evidence](verification/array-rse-generated.json.gz).', '',
              'On the recorded pinned core, each of the eight existing SAXPY controls was run '
              'with the exact previously recorded flag-off/on executable hashes. Each pair '
              'was adjacent, with its orientation alternated and its place in the round rotated; '
              'one warmup and ten measured pairs per case. Every complete numerical output, including '
              'the natural guard and checked bias, passed. The paired ratio is the median of '
              'per-round kernel time ratios (enabled/disabled), not a confidence interval. '
              'Process medians include launch/capture. Identical-native-binary pairs are controls '
              'for timing noise.', '',
              '|Initialization|Repeat a|Repeat b|Identical binaries|Off median (µs)|On median (µs)|Off min–max (µs)|On min–max (µs)|Paired on/off median (range)|Process off/on medians (ms)|',
              '|---|---|---|---|---:|---:|---:|---:|---:|---:|']
    for (v,a,b),r in timed.items():
        lines.append(f"|{v}|{a}|{b}|{r['same_binary']}|{r['off_median']*1e6:.3f}|{r['on_median']*1e6:.3f}|"
                     f"{r['off_min']*1e6:.3f}–{r['off_max']*1e6:.3f}|{r['on_min']*1e6:.3f}–{r['on_max']*1e6:.3f}|"
                     f"{r['paired_median']:.3f}× ({r['paired_min']:.3f}–{r['paired_max']:.3f})|"
                     f"{r['off_wall']/1e6:.3f}/{r['on_wall']/1e6:.3f}|")
    lines += ['', 'Extremely short kernels and shared-host scheduling limit causal conclusions. '
              'Retain outliers and adverse cases; this experiment does not justify an automatic profitability '
              'policy or add distinct Hyperfine workload identities. '
              '[Raw paired samples](verification/saxpy-array-rse-timing.json.gz) · '
              '[Protocol](../bench/README.md#paired-array-rse-timing).']
    long=validate_rse_long(
        json.loads(gzip.decompress((METRICS/'verification/saxpy-array-rse-long.json.gz').read_bytes())),
        json.loads(gzip.decompress((METRICS/'verification/saxpy-array-rse-timing.json.gz').read_bytes())),ROOT)
    lines += ['', '## Initialization proof repeat-length sensitivity', '',
              'Repeat the same eight source controls with 1,048,576 in-process kernel iterations '
              'instead of 2,048. The compiler/runtime hashes, CPU model, pinned core and LLVM '
              'version agree with the short control. The source changes only the repeat bound; '
              'each recompiled arm retains its own native binary hash and complete LLVM/assembly. '
              'Eight accepted direct runs and every flag-off/on observation passed the full '
              'numerical oracle; one warmup plus ten balanced adjacent pairs per case. '
              'No new comparable Hyperfine workload identity is counted.', '',
              '|Initialization|Repeat a|Repeat b|Identical binaries|Off median (ms)|On median (ms)|Paired on/off median (range)|Scalar fadds off/on|Vector fadds off/on|',
              '|---|---|---|---|---:|---:|---:|---:|---:|']
    for (v,a,b),r in long.items():
        lines.append(f"|{v}|{a}|{b}|{r['same_binary']}|{r['off']*1e3:.3f}|{r['on']*1e3:.3f}|"
                     f"{r['ratio']:.3f}× ({r['ratio_range'][0]:.3f}–{r['ratio_range'][1]:.3f})|"
                     f"{r['off_shape']['scalar_fadd']}/{r['on_shape']['scalar_fadd']}|"
                     f"{len(r['off_shape']['vector_widths'])}/{len(r['on_shape']['vector_widths'])}|")
    lines += ['', 'The longer control reduces timer resolution concerns, but unchanged-binary controls '
              'still vary and some changed-binary pairs are adverse. No samples are discarded. '
              'These are existing short-width kernels on one shared host, not a general profitability rule. '
              '[Raw longer-repeat observations and code shape](verification/saxpy-array-rse-long.json.gz) · '
              '[Reproduction](../bench/README.md#repeat-length-sensitivity).']
    checked_raw=load_checked_saxpy(METRICS/'verification/saxpy-checked-composition.json')
    checked=validate_checked_saxpy(checked_raw,ROOT)
    observations=checked_raw['observations']
    trap_count=sum(len(c['traps']) for c in checked_raw['cases'])
    mode_count=sum(len(c['modes']) for c in checked_raw['cases'])
    same_reference=sum(r['same_reference_binary'] and r['same_reference_asm'] for r in checked.values())
    lines += ['', '## Checked short-width serial composition', '',
              f'The [matched archive](verification/saxpy-checked-composition.json) contains {mode_count} native '
              f'build configurations, {trap_count} exact checked bounds traps and {len(observations)} full numerical '
              f'outputs ({sum(r["round"]<0 for r in observations)} warmups and '
              f'{sum(r["round"]>=0 for r in observations)} measured). All checked traps preserved the preceding print, '
              'exit code and precise index diagnostic; no unchecked invalid source was executed. '
              f'All {same_reference}/{len(checked)} accepted/current direct executable and emitted-assembly pairs '
              'had identical hashes. The two input controls retain the existing short widths and the long-repeat '
              'protocol; no extra comparable Hyperfine workload is counted. C++ uses unchecked vector subscripting '
              'and is a numerical and timing reference, not an equivalent trapping language. '
              'The raw named JSON chunks retain every sample and complete LLVM/assembly without opaque compression. '
              'No default pass choice is changed.', '',
              '|Width|Repeat store|Level|Safety|C++ ms|Accepted ms|Direct ms|Graph ms|Composed ms|+RSE ms|Paired RSE/composed (range)|Same binary|',
              '|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|']
    for (n,repeated,level,safety),r in checked.items():
        m=r['median']
        arms=['cpp',*(family+'-'+safety for family in ('accepted','direct','graph','composed','rse'))]
        times='|'.join(f'{m[mode]*1e3:.3f}' for mode in arms)
        lines.append(f"|{n}|{repeated}|O{level}|{safety}|{times}|"
                     f"{r['rse_composed_ratio']:.3f}× ({r['rse_composed_range'][0]:.3f}–{r['rse_composed_range'][1]:.3f})|"
                     f"{r['same_binary']}|")
    lines += ['', 'Ratios below use medians of identical sources and optimization levels. '
              'The individual per-round RSE/composed ratios above use paired samples instead.', '',
              '|Level|Safety|Direct / C++ range|Direct within 1.3× C++|Composed / C++ range|',
              '|---|---|---:|---:|---:|']
    for level in (2,3):
        for safety in ('checked','unchecked'):
            selected=[r['median'] for (_,_,l,s),r in checked.items() if (l,s)==(level,safety)]
            ratios=[r['direct-'+safety]/r['cpp'] for r in selected]
            composed=[r['composed-'+safety]/r['cpp'] for r in selected]
            lines.append(f"|O{level}|{safety}|{min(ratios):.3f}–{max(ratios):.3f}×|"
                         f"{sum(v<=1.3 for v in ratios)}/{len(ratios)}|{min(composed):.3f}–{max(composed):.3f}×|")
    lines += ['', 'Static whole-module scalar/vector fadd counts for the natural initialization (checked). '
              'These are emitted instructions, not dynamic instruction counts.', '',
              '|Width|Level|Direct scalar/vector|Composed scalar/vector|+RSE scalar/vector|',
              '|---:|---|---:|---:|---:|']
    for (n,repeated,level,safety),r in checked.items():
        if repeated or safety!='checked':
            continue
        shapes=r['shapes']
        counts=[f"{shapes[m]['scalar_fadd']}/{len(shapes[m]['vector_widths'])}" for m in
                ('direct-checked','composed-checked','rse-checked')]
        lines.append(f"|{n}|O{level}|"+'|'.join(counts)+'|')
    focus=checked_saxpy_focus_loop(checked_raw)
    lines += ['', 'For the archived checked O2 natural width-32 assembly, the main function has one '
              'self-targeted backedge and a decrement of 16 in all four current graph/direct modes. '
              'Count static packed arithmetic and stack operands within that backedge, excluding the '
              'prologue and post-loop code.', '',
              '|Mode|Packed multiplies|Packed adds|Instructions with stack operand|Packed stack stores|',
              '|---|---:|---:|---:|---:|']
    for mode,r in focus.items():
        lines.append(f"|{mode}|{r['packed_multiply']}|{r['packed_add']}|"
                     f"{r['stack_operand_instructions']}|{r['packed_stack_stores']}|")
    lines += ['', 'This focused x86-64 shape shows a different retention of intermediate values: '
              'direct/ordinary graph keep the repeated arithmetic in registers, whereas the late '
              'composition repeats packed multiplies and stack stores. This is static evidence '
              'for isolating the schedule, not a measured instruction or cache-miss count.']
    changed=[r['rse_composed_ratio'] for r in checked.values() if not r['same_binary']]
    unchanged=[r['rse_composed_ratio'] for r in checked.values() if r['same_binary']]
    lines += ['', f'The median paired RSE/composed ratios across changed-binary rows range '
              f'{min(changed):.3f}–{max(changed):.3f}×; across identical-binary rows '
              f'{min(unchanged):.3f}–{max(unchanged):.3f}×. These are row medians, not within-row bounds. '
              'Identical-binary dispersion and adverse cases limit causal interpretation. O2 direct already '
              'has packed arithmetic in these controls; the complete serial composition may change the '
              'schedule without improving numerical performance. The O3 direct slowdown also occurs on the '
              'accepted baseline. Inspect schedule differences and residual memory traffic before choosing any '
              'profitability policy. [Protocol and reproduction](../bench/README.md#checked-short-width-serial-composition) · '
              '[Archive checks](../tests/saxpy_checked_evidence_checks.py).']
    from saxpy_late_cleanup_evidence import load as load_cleanup, validate as validate_cleanup, focus_loop as cleanup_focus
    from saxpy_late_cleanup import FAMILIES as CLEANUP_FAMILIES
    cleanup_raw = load_cleanup(METRICS/'verification/saxpy-late-cleanup.json')
    cleanup = validate_cleanup(cleanup_raw)
    loop = cleanup_focus(cleanup_raw)
    lines += ['', '## Opt-in post-unroll cleanup', '',
              'This matched experiment isolates an explicit serial LLVM post-unroll cleanup policy. '
              'The old direct, graph, none, late and late+RSE schedules retain identical '
              f"LLVM IR, assembly and executable hashes across all {sum(len(c['unchanged']) for c in cleanup_raw['cases'])} matched prior-schedule controls. "
              'The compiler is not made default; no parallel policy or language semantics change.', '',
              f"Host: {cleanup_raw['host']['cpu']}, logical CPU {cleanup_raw['host']['core']}, "
              f"LLVM {cleanup_raw['host']['llvm']}. "
              f"{len(cleanup_raw['observations']):,} complete native outputs including one warmup per mode; "
              f"{sum(len(c['traps']) for c in cleanup_raw['cases'])} checked bounds-trap controls. "
              'All outputs matched independent oracles; unchecked invalid programs were not run. '
              'Same short widths, natural/redundant store, paired ten measured rounds, checked and unchecked kept separate. '
              '[Raw index](verification/saxpy-late-cleanup.json).', '',
              '|Width|Repeat store|Level|Safety|C++ ms|Direct ms|Late ms|Clean ms|RSE ms|RSE+clean ms|'
              'Paired clean/late median (range)|Paired RSE-clean/RSE median (range)|',
              '|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|']
    for (n,repeated,level,safety), row in cleanup.items():
        names = ('cpp', *(f'{f}:{safety}' for f in CLEANUP_FAMILIES))
        times = '|'.join(f"{row['medians'][m]*1000:.3f}" for m in names)
        ratios = '|'.join(f'{p[0]:.3f}× ({p[1]:.3f}–{p[2]:.3f})' for p in row['paired'].values())
        lines.append(f'|{n}|{repeated}|O{level}|{safety}|{times}|{ratios}|')
    lines += ['', '|Level|Safety|Clean/C++ median ratio range|Within 1.3× C++|Paired clean/late row-median range|'
              'Paired RSE-clean/RSE row-median range|', '|---|---|---:|---:|---:|---:|']
    for level in (2,3):
        for safety in ('checked','unchecked'):
            selected = [v for k,v in cleanup.items() if k[2:]==(level,safety)]
            ratios = [v['medians']['clean:'+safety]/v['medians']['cpp'] for v in selected]
            paired = [[v['paired'][f][0] for v in selected] for f in ('late','rse')]
            lines.append(f'|O{level}|{safety}|{min(ratios):.3f}–{max(ratios):.3f}×|'
                         f'{sum(x<=1.3 for x in ratios)}/{len(ratios)}|'
                         f'{min(paired[0]):.3f}–{max(paired[0]):.3f}×|{min(paired[1]):.3f}–{max(paired[1]):.3f}×|')
    lines += ['', 'Focused O2 checked natural width-32 static backedge (not dynamic instruction counts):', '',
              '|Mode|Packed multiplies|Packed adds|Instructions with stack operand|Packed stack stores|',
              '|---|---:|---:|---:|---:|']
    for mode, counts in loop.items():
        lines.append(f"|{mode}|{counts['packed_multiply']}|{counts['packed_add']}|"
                     f"{counts['stack_operand_instructions']}|{counts['packed_stack_stores']}|")
    pairs = [v['paired'][f] for v in cleanup.values() for f in ('late','rse')]
    lines += ['', f'{sum(p[0]<1 for p in pairs)}/{len(pairs)} paired row medians favor cleanup; '
              f'{sum(p[2]>=1 for p in pairs)} rows include at least one slower-or-equal individual pair. '
              f'{sum(p[3] for p in pairs)} rows have identical cleanup/late binary hashes. '
              'These shared-host short-loop measurements are not a general profitability rule. '
              'The lower stack and multiply counts are static shape evidence, not hardware performance counters. '
              'Keep the policy opt-in; broaden evidence to matrix, stencil, long-tail and ordered reduction kernels '
              'before considering default selection. [Protocol](../bench/README.md#opt-in-post-unroll-cleanup) · '
              '[Regression](../tests/ir_late_cleanup.py) · [Archive checks](../tests/saxpy_late_cleanup_checks.py).']
    from late_cleanup_breadth_evidence import load as load_breadth, validate as validate_breadth
    from late_cleanup_breadth import FAMILIES as BREADTH_FAMILIES
    breadth_raw = load_breadth(METRICS/'verification/late-cleanup-breadth.json')
    breadth = validate_breadth(breadth_raw, ROOT)
    lines += ['', '## Broad matched post-unroll cleanup controls', '',
              'The [raw index](verification/late-cleanup-breadth.json) ties the measured compiler '
              'to the previously verified cleanup binary and the accepted direct reference. '
              'Long-tail SAXPY, ordered dot, rectangular matvec and halo stencil reuse existing '
              'workload identities, O2/O3 with checked and unchecked cohorts separate. '
              f"{len(breadth_raw['cases'])} shapes, {sum(len(c['modes']) for c in breadth_raw['cases'])} native configurations, "
              f"{len(breadth_raw['observations']):,} complete native output observations including warmups. "
              f"Host: {breadth_raw['host']['cpu']}, logical CPU {breadth_raw['host']['core']}; "
              f"LLVM {breadth_raw['host']['llvm']}. Every output matched an independent oracle. "
              'Actual timing lines and one byte-identical full numerical suffix per shape reconstruct '
              'the complete stdout hash for every process. This is a paired native study, not an additional '
              'Hyperfine cohort, new test identity or fuzz campaign.', '',
              '|Kernel|Shape / repetitions|Level|Safety|C++ ms|Accepted ms|Direct ms|Late ms|Clean ms|Paired clean/late median (range)|Same clean/late binary|',
              '|---|---|---|---|---:|---:|---:|---:|---:|---:|---|']
    for (family,args,level,safety), row in breadth.items():
        names=('cpp',*(f'{f}:{safety}' for f in BREADTH_FAMILIES))
        times='|'.join(f"{row['medians'][m]*1000:.5f}" for m in names)
        a,b,c=row['paired']
        lines.append(f"|{family}|{' × '.join(map(str,args))}|O{level}|{safety}|{times}|{a:.3f}× ({b:.3f}–{c:.3f})|{row['same']}|")
    lines += ['', '|Kernel|Level|Safety|Clean/C++ ratio range|Within 1.3× C++|Paired clean/late row-median range|',
              '|---|---|---|---:|---:|---:|']
    for family in dict.fromkeys(k[0] for k in breadth):
        for level in (2,3):
            for safety in ('checked','unchecked'):
                selected=[v for k,v in breadth.items() if k[0]==family and k[2:]==(level,safety)]
                ratios=[v['medians']['clean:'+safety]/v['medians']['cpp'] for v in selected]
                pairs=[v['paired'][0] for v in selected]
                lines.append(f'|{family}|O{level}|{safety}|{min(ratios):.3f}–{max(ratios):.3f}×|'
                             f'{sum(x<=1.3 for x in ratios)}/{len(ratios)}|{min(pairs):.3f}–{max(pairs):.3f}×|')
    direct_ratios=[v['medians']['clean:'+k[-1]]/v['medians']['direct:'+k[-1]] for k,v in breadth.items()]
    accepted_ratios=[v['medians']['clean:'+k[-1]]/v['medians']['accepted:'+k[-1]] for k,v in breadth.items()]
    lines += ['',
              f'Cleanup/current direct ratios range {min(direct_ratios):.3f}–{max(direct_ratios):.3f}× '
              f'({sum(x>1 for x in direct_ratios)}/{len(direct_ratios)} rows slower); '
              f'cleanup/accepted direct ratios range {min(accepted_ratios):.3f}–{max(accepted_ratios):.3f}×. '
              'The worst current-direct ratios are rectangular matvec 33×31 O3, despite improvements over late. '
              'Meeting the C++ target does not make the experimental schedule preferable to the direct baseline.',
              '',
              f"{sum(v['baseline_same'] for v in breadth.values())}/{len(breadth)} accepted/current direct binary fingerprints match; "
              f"{sum(v['same'] for v in breadth.values())} cleanup/late binary fingerprints match. "
              f"{sum(v['paired'][0]<1 for v in breadth.values())}/{len(breadth)} paired row medians favor cleanup, "
              f"{sum(v['paired'][2]>=1 for v in breadth.values())} include a slower-or-equal individual pair. "
              'Preserve all adverse timings and identical-binary dispersion. This one-host sample does not '
              'establish an automatic schedule or general performance rule; the option remains explicit. '
              '[Protocol](../bench/README.md#broad-matched-post-unroll-cleanup-controls) · '
              '[Evidence tests](../tests/late_cleanup_breadth_checks.py).']
    from matvec_schedule_evidence import load as load_schedule, report as schedule_report
    lines += schedule_report(load_schedule(METRICS/'verification/matvec-schedule.json'))
    from matvec_target_evidence import load as load_target, report as target_report
    lines += target_report(load_target(METRICS/'verification/matvec-target-controls.json'))
    (METRICS / 'RESULTS.md').write_text('\n'.join(lines) + '\n')
    readme = Path('README.md')
    start, end = '<!-- benchmark-start -->', '<!-- benchmark-end -->'
    if readme.exists() and start in readme.read_text():
        original = readme.read_text()
        require(original.count(start) == original.count(end) == 1, 'bad README markers')
        table = ['|Kernel|Extent|Axiom ms|C++ ms|Axiom / C++|', '|---|---:|---:|---:|---:|']
        for r in rows:
            m = r['ms']
            table.append(f"|{r['kernel']}|{r['n']:,}|{m['axiom']:.4f}|{m['cpp']:.4f}|{r['ratio']:.3f}×|")
        readme.write_text(original.split(start)[0] + start + '\n\n' + '\n'.join(table) +
                          '\n\n' + end + original.split(end)[1])


if __name__ == '__main__':
    report()
