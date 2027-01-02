"""Check release reporting against damaged copies of the saved build evidence."""
import gzip
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import collect_metrics as metrics


class Evidence(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        shutil.copytree(ROOT / 'metrics/verification', self.folder / 'verification')
        for name in ('analysis.json', 'coverage.json', 'ir.json'):
            shutil.copyfile(ROOT / 'metrics' / name, self.folder / name)
        self.matrix = self.folder / 'verification/matrix.json'
        self.data = json.loads(self.matrix.read_text())
        self.log = self.folder / 'verification/asan.log'

    def reject(self, reason):
        self.matrix.write_text(json.dumps(self.data))
        with patch.object(metrics, 'METRICS', self.folder), patch.object(
            metrics, 'defect_counts', side_effect=AssertionError('invalid record reached report generation')
        ):
            with self.assertRaisesRegex(ValueError, reason):
                metrics.report()

    def test_partial_matrix(self):
        del self.data['asan']
        self.reject('missing configuration asan')

    def test_missing_commands(self):
        self.data['debug']['commands'].clear()
        self.reject('debug')

    def test_wrong_total(self):
        self.data['gccrelease']['ctest_count'] += 1
        self.reject('gccrelease')

    def test_inflated_checks(self):
        self.data['release']['checks'] += 1
        self.reject('release checks')

    def test_concatenated_logs(self):
        self.log.write_text(self.log.read_text() * 2)
        self.reject('asan')

    def test_sanitizer_diagnostic(self):
        self.log.write_text(self.log.read_text() + 'runtime error: signed integer overflow\n')
        self.reject('asan')

    def test_diagnostics_with_success_status(self):
        path = self.folder / 'analysis.json'
        quality = json.loads(path.read_text())
        quality['diagnostics'] = ['src/example.cpp:1:1: warning: diagnostic']
        path.write_text(json.dumps(quality))
        self.reject('static analysis')


class ScalarEvidence(unittest.TestCase):
    def setUp(self):
        self.rows = [json.loads(line) for line in
                     (ROOT / 'metrics/verification/scalar-paths.jsonl').read_text().splitlines()]
        self.phases = json.loads((ROOT / 'metrics/verification/dead-stores.json').read_text())
        self.case = self.phases['inputs']['tests/lit/ir/dead_store.ax']['modes']

    def test_missing_observation(self):
        with self.assertRaisesRegex(ValueError, 'missing'):
            metrics.validate_scalar_paths(self.rows[1:])

    def test_missing_program(self):
        digest = self.rows[0]['sha256']
        with self.assertRaisesRegex(ValueError, 'missing'):
            metrics.validate_scalar_paths([r for r in self.rows if r['sha256'] != digest])

    def test_duplicate_route(self):
        self.rows[1] = self.rows[0]
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            metrics.validate_scalar_paths(self.rows)

    def test_same_wrong_answer_across_routes(self):
        for row in self.rows:
            row['status'] = 0
        with self.assertRaisesRegex(ValueError, 'outcome'):
            metrics.validate_scalar_paths(self.rows)

    def test_wrong_source(self):
        self.rows[0]['source'] = 'other.ax'
        with self.assertRaisesRegex(ValueError, 'source'):
            metrics.validate_scalar_paths(self.rows)

    def test_short_timing_series(self):
        self.case['-O2']['on']['samples'].pop()
        with self.assertRaisesRegex(ValueError, 'timing'):
            metrics.scalar_pass_table(self.phases)

    def test_wrong_graph(self):
        self.case['-O0']['off']['graph']['instructions'] += 1
        with self.assertRaisesRegex(ValueError, 'graph'):
            metrics.scalar_pass_table(self.phases)

    def test_inconsistent_llvm_counts(self):
        off = self.case['-O2']['off']
        self.case['-O2']['on']['llvm_sha256'] = off['llvm_sha256']
        self.case['-O2']['on']['llvm_instructions'] = off['llvm_instructions'] + 1
        with self.assertRaisesRegex(ValueError, 'LLVM'):
            metrics.scalar_pass_table(self.phases)



class ConstantEvidence(unittest.TestCase):
    def setUp(self):
        self.rows = [json.loads(line) for line in
                     (ROOT / 'metrics/verification/constant-paths.jsonl').read_text().splitlines()]
        self.phases = json.loads((ROOT / 'metrics/verification/constant-phases.json').read_text())
        self.case = self.phases['inputs']['tests/lit/ir/constant_slots.ax']['modes']

    def test_missing_constant_observation(self):
        with self.assertRaisesRegex(ValueError, 'missing constant observations'):
            metrics.validate_constant_paths(self.rows[:-1])

    def test_duplicate_constant_observation(self):
        self.rows[-1] = self.rows[0]
        with self.assertRaisesRegex(ValueError, 'duplicate constant observation'):
            metrics.validate_constant_paths(self.rows)

    def test_wrong_constant_result(self):
        self.rows[0]['stdout'] = 'unverified\n'
        with self.assertRaisesRegex(ValueError, 'wrong constant outcome'):
            metrics.validate_constant_paths(self.rows)

    def test_missing_pass_setting(self):
        del self.case['-O2']['both']
        with self.assertRaisesRegex(ValueError, 'missing constant pass setting'):
            metrics.constant_pass_table(self.phases)

    def test_changed_constant_graph(self):
        self.case['-O2']['cprop']['graph']['loads'] += 1
        with self.assertRaisesRegex(ValueError, 'inconsistent constant graph'):
            metrics.constant_pass_table(self.phases)

    def test_invalid_phase_time(self):
        self.case['-O2']['cprop']['samples'][0]['irgen_ns'] = 0
        with self.assertRaisesRegex(ValueError, 'invalid constant phase timing'):
            metrics.constant_pass_table(self.phases)


class CallEvidence(unittest.TestCase):
    def setUp(self):
        self.rows = [json.loads(line) for line in
                     (ROOT / 'metrics/verification/call-paths.jsonl').read_text().splitlines()]

    def test_missing_call_observation(self):
        with self.assertRaisesRegex(ValueError, 'missing call observations'):
            metrics.validate_call_paths(self.rows[:-1])

    def test_duplicate_call_observation(self):
        self.rows[-1] = self.rows[0]
        with self.assertRaisesRegex(ValueError, 'duplicate call observation'):
            metrics.validate_call_paths(self.rows)

    def test_wrong_call_result(self):
        self.rows[0]['stdout'] = 'not the expected trace\n'
        with self.assertRaisesRegex(ValueError, 'wrong call outcome'):
            metrics.validate_call_paths(self.rows)


class ScalingEvidence(unittest.TestCase):
    def setUp(self):
        self.record = json.loads((ROOT / 'metrics/verification/constant-scale.json').read_text())
        self.case = self.record['cases']['1000']

    def test_missing_scale_input(self):
        del self.record['cases']['100']
        with self.assertRaisesRegex(ValueError, 'scaling input inventory'):
            metrics.constant_scale_table(self.record)

    def test_missing_scale_sample(self):
        self.case['modes']['baseline']['samples'].pop()
        with self.assertRaisesRegex(ValueError, 'invalid scaling samples'):
            metrics.constant_scale_table(self.record)

    def test_inconsistent_optimized_graph(self):
        for row in self.case['modes']['candidate']['samples']:
            row['dump_sha256'] = 'f' * 64
        with self.assertRaisesRegex(ValueError, 'changed optimized scaling graph'):
            metrics.constant_scale_table(self.record)


class BuiltinEvidence(unittest.TestCase):
    def setUp(self):
        self.rows = [json.loads(line) for line in
                     (ROOT / 'metrics/verification/builtin-paths.jsonl').read_text().splitlines()]

    def test_missing_builtin_observation(self):
        with self.assertRaisesRegex(ValueError, 'missing builtin observations'):
            metrics.validate_builtin_paths(self.rows[:-1])

    def test_wrong_builtin_result(self):
        self.rows[0]['stdout'] = '3\n'
        with self.assertRaisesRegex(ValueError, 'wrong builtin outcome'):
            metrics.validate_builtin_paths(self.rows)


class ProcedureEvidence(unittest.TestCase):
    def setUp(self):
        self.rows = [json.loads(line) for line in
                     (ROOT / 'metrics/verification/procedure-paths.jsonl').read_text().splitlines()]

    def test_missing_procedure_observation(self):
        with self.assertRaisesRegex(ValueError, 'missing procedure observations'):
            metrics.validate_procedure_paths(self.rows[:-1])

    def test_wrong_procedure_result(self):
        self.rows[0]['stdout'] = 'not the expected trace\n'
        with self.assertRaisesRegex(ValueError, 'wrong procedure outcome'):
            metrics.validate_procedure_paths(self.rows)


class ArrayEvidence(unittest.TestCase):
    def setUp(self):
        self.rows = [json.loads(line) for line in
                     (ROOT / 'metrics/verification/array-paths.jsonl').read_text().splitlines()]

    def test_missing_array_observation(self):
        with self.assertRaisesRegex(ValueError, 'missing array observations'):
            metrics.validate_array_paths(self.rows[:-1])

    def test_wrong_array_result(self):
        self.rows[0]['stdout'] = 'not the expected trace\n'
        with self.assertRaisesRegex(ValueError, 'wrong array outcome'):
            metrics.validate_array_paths(self.rows)

    def test_duplicate_array_observation(self):
        self.rows[-1] = self.rows[0]
        with self.assertRaisesRegex(ValueError, 'duplicate array observation'):
            metrics.validate_array_paths(self.rows)


class GraphRuntimeEvidence(unittest.TestCase):
    def setUp(self):
        raw = gzip.decompress((ROOT / 'metrics/verification/graph-runtime.jsonl.gz').read_bytes())
        self.rows = [json.loads(line) for line in raw.splitlines()]

    def test_complete_graph_runtime(self):
        _, table = metrics.graph_runtime_table(self.rows)
        self.assertEqual(len(table), 14)

    def test_missing_graph_runtime_sample(self):
        with self.assertRaisesRegex(ValueError, 'missing graph runtime samples'):
            metrics.graph_runtime_table(self.rows[:-1])

    def test_changed_executable(self):
        self.rows[-1]['binary_sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'changed graph runtime executable'):
            metrics.graph_runtime_table(self.rows)

    def test_wrong_graph_checksum(self):
        for row in self.rows[1:]:
            if row['kernel'] == 'matmul' and row['n'] == 128 and row['mode'] == 'graph_checked':
                row['checksum'] *= 2
        with self.assertRaisesRegex(ValueError, r'checksum differs from C\+\+'):
            metrics.graph_runtime_table(self.rows)

    def test_wrong_graph_runtime_timing(self):
        self.rows[-1]['kernel_seconds'] = -1.0
        with self.assertRaisesRegex(ValueError, 'invalid graph runtime timing'):
            metrics.graph_runtime_table(self.rows)


class AliasEvidence(unittest.TestCase):
    def setUp(self):
        raw = gzip.decompress((ROOT / 'metrics/verification/alias-runtime.jsonl.gz').read_bytes())
        self.rows = [json.loads(line) for line in raw.splitlines()]
        self.paths = [json.loads(line) for line in
                      (ROOT / 'metrics/verification/alias-paths.jsonl').read_text().splitlines()]
        self.codegen = json.loads(gzip.decompress(
            (ROOT / 'metrics/verification/alias-codegen.json.gz').read_bytes()))

    def test_complete_alias_records(self):
        header, table = metrics.alias_runtime_table(self.rows)
        self.assertEqual(len(table), 14)
        self.assertEqual(len(metrics.alias_codegen_table(self.codegen, header)), 10)
        self.assertEqual(metrics.validate_alias_paths(self.paths), 2)

    def test_missing_alias_sample(self):
        with self.assertRaisesRegex(ValueError, 'missing graph runtime samples'):
            metrics.alias_runtime_table(self.rows[:-1])

    def test_wrong_alias_source_map(self):
        self.rows[0]['after_sources']['include/axiom/ir.hpp'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'wrong alias compiler provenance'):
            metrics.alias_runtime_table(self.rows)

    def test_wrong_alias_codegen_compiler(self):
        self.codegen['compilers']['before'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'alias codegen compiler mismatch'):
            metrics.alias_codegen_table(self.codegen, self.rows[0])

    def test_changed_assembly(self):
        self.codegen['cases'][0]['assembly_kernel'] += '\n'
        with self.assertRaisesRegex(ValueError, 'changed preserved hot kernel'):
            metrics.alias_codegen_table(self.codegen, self.rows[0])

    def test_missing_alias_path(self):
        with self.assertRaisesRegex(ValueError, 'missing alias observations'):
            metrics.validate_alias_paths(self.paths[:-1])


class ArrayReplayEvidence(unittest.TestCase):
    def setUp(self):
        self.campaign = json.loads((ROOT / 'metrics/fuzz-array-20261217T112106Z.json').read_text())
        base = ROOT / 'metrics/verification'
        self.record = json.loads((base / 'array-corpus-replay.json').read_text())
        self.archive = (base / 'array-corpus.tar.gz').read_bytes()
        self.log = gzip.decompress((base / 'array-corpus-replay.log.gz').read_bytes())

    def test_complete_corpus_replay(self):
        self.assertEqual(metrics.validate_array_replay(self.campaign, self.record,
                                                       self.archive, self.log), (813, 814))

    def test_archive_changed(self):
        with self.assertRaisesRegex(ValueError, 'invalid array replay provenance'):
            metrics.validate_array_replay(self.campaign, self.record, self.archive + b'x', self.log)

    def test_replay_not_part_of_total(self):
        self.record['included_in_campaign_totals'] = True
        with self.assertRaisesRegex(ValueError, 'invalid array replay provenance'):
            metrics.validate_array_replay(self.campaign, self.record, self.archive, self.log)

    def test_wrong_seed_in_archive(self):
        self.campaign['seeds']['seed-0'] = '11'
        with self.assertRaisesRegex(ValueError, 'changed saved array corpus'):
            metrics.validate_array_replay(self.campaign, self.record, self.archive, self.log)

    def test_wrong_execution_count(self):
        self.record['executions'] += 1
        with self.assertRaisesRegex(ValueError, 'incomplete or failed'):
            metrics.validate_array_replay(self.campaign, self.record, self.archive, self.log)


class SimdEvidence(unittest.TestCase):
    def setUp(self):
        raw = gzip.decompress((ROOT / 'metrics/verification/simd-paths.jsonl.gz').read_bytes())
        self.rows = [json.loads(line) for line in raw.splitlines()]

    def test_complete_simd_observations(self):
        self.assertEqual(metrics.simd_results(self.rows), (10, 80))

    def test_missing_simd_native(self):
        with self.assertRaisesRegex(ValueError, 'missing or reordered SIMD'):
            metrics.simd_results(self.rows[:1] + self.rows[2:])

    def test_wrong_simd_output(self):
        self.rows[1]['stdout'] = '0\n'
        with self.assertRaisesRegex(ValueError, 'wrong SIMD output'):
            metrics.simd_results(self.rows)

    def test_changed_simd_source(self):
        self.rows[1]['source_sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'invalid SIMD evidence source'):
            metrics.simd_results(self.rows)

    def test_missing_simd_assembly(self):
        self.rows[-1]['assembly'] = 'ret'
        with self.assertRaisesRegex(ValueError, 'missing preserved SIMD assembly'):
            metrics.simd_results(self.rows)


class TilingEvidence(unittest.TestCase):
    def setUp(self):
        self.rows = metrics.read_tiling_rows(ROOT / 'metrics/verification/tiling-runtime')

    def test_complete_tiling_experiment(self):
        _, table = metrics.tiling_table(self.rows)
        self.assertEqual(len(table), 30)

    def test_complete_tiling_correctness_record(self):
        base = ROOT / 'metrics/verification'
        record = json.loads((base / 'tiling-correctness.json').read_text())
        raw = (base / 'tiling-correctness.log').read_bytes()
        self.assertEqual(metrics.validate_tiling_correctness(record, raw, self.rows[0]), 140)
        with self.assertRaisesRegex(ValueError, 'wrong tiling correctness provenance'):
            metrics.validate_tiling_correctness(record, raw+b'\n', self.rows[0])

    def test_missing_sample(self):
        with self.assertRaisesRegex(ValueError, 'incomplete or extra tiling records'):
            metrics.tiling_table(self.rows[:-1])

    def test_reordered_round(self):
        self.rows[2], self.rows[3] = self.rows[3], self.rows[2]
        with self.assertRaisesRegex(ValueError, 'missing, duplicated or reordered tiling sample'):
            metrics.tiling_table(self.rows)

    def test_wrong_oracle(self):
        self.rows[1]['output_sha256'] = '0'*64
        with self.assertRaisesRegex(ValueError, 'wrong tiling C[+][+] oracle output'):
            metrics.tiling_table(self.rows)

    def test_wrong_element_digest(self):
        self.rows[-1]['output_sha256'] = '0'*64
        with self.assertRaisesRegex(ValueError, 'wrong tiling source, binary or output'):
            metrics.tiling_table(self.rows)

    def test_wrong_binary(self):
        self.rows[-1]['binary_sha256'] = '0'*64
        with self.assertRaisesRegex(ValueError, 'changed tiling binary'):
            metrics.tiling_table(self.rows)

    def test_impossible_kernel_time(self):
        self.rows[-1]['kernel_seconds'] = self.rows[-1]['wall_ns']/1e9+1
        with self.assertRaisesRegex(ValueError, 'invalid tiling timing'):
            metrics.tiling_table(self.rows)


class RowBlocksEvidence(unittest.TestCase):
    def setUp(self):
        self.rows = metrics.read_row_blocks(ROOT / 'metrics/verification/row-blocks-runtime')

    def test_complete_row_blocks(self):
        _, timing, code = metrics.row_blocks_tables(self.rows)
        self.assertEqual((len(timing), len(code)), (8, 20))
        folder = ROOT / 'metrics/verification'
        self.assertEqual(metrics.validate_row_blocks_correctness(
            json.loads((folder / 'row-blocks-correctness.json').read_text()),
            (folder / 'row-blocks-correctness.log').read_bytes(), self.rows[0]), 70)

    def test_missing_sample(self):
        with self.assertRaisesRegex(ValueError, 'incomplete row-block records'):
            metrics.row_blocks_tables(self.rows[:-1])

    def test_changed_trace(self):
        self.rows[2]['arithmetic_trace'] += ' vaddpd'
        with self.assertRaisesRegex(ValueError, 'changed row-block arithmetic trace'):
            metrics.row_blocks_tables(self.rows)

    def test_changed_remark(self):
        self.rows[2]['remarks'] += ' loop-vectorize ax.kernel Vectorized: width: 16'
        with self.assertRaisesRegex(ValueError, 'changed row-block arithmetic trace'):
            metrics.row_blocks_tables(self.rows)

    def test_wrong_output(self):
        self.rows[-1]['output_sha256'] = '0'*64
        with self.assertRaisesRegex(ValueError, 'wrong row-block source, binary or output'):
            metrics.row_blocks_tables(self.rows)

    def test_impossible_time(self):
        self.rows[-1]['kernel_seconds'] = -1
        with self.assertRaisesRegex(ValueError, 'invalid row-block timing'):
            metrics.row_blocks_tables(self.rows)

class ParallelEvidence(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        for p in (ROOT / 'metrics/verification').glob('parallel-*'):
            shutil.copyfile(p, self.folder / p.name)
        self.record = json.loads((self.folder / 'parallel-runtime.json').read_text())

    def validate(self):
        return metrics.validate_parallel(self.record, self.folder)

    def test_complete_runtime_record(self):
        result = self.validate()
        self.assertGreater(result['lines']['count'], 0)
        self.assertGreater(result['branches']['covered'], 0)

    def test_missing_race_check(self):
        del self.record['modes']['tsan']
        with self.assertRaisesRegex(ValueError, 'missing bounded-runtime verification mode'):
            self.validate()

    def test_failed_race_check(self):
        self.record['modes']['tsan']['returncode'] = 1
        with self.assertRaisesRegex(ValueError, 'wrong or failed bounded-runtime configuration'):
            self.validate()

    def test_changed_source_provenance(self):
        self.record['source_hashes']['runtime/axiom_parallel.c'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'wrong bounded-runtime source provenance'):
            self.validate()

    def test_changed_log(self):
        p = self.folder / 'parallel-tsan.log'
        p.write_bytes(p.read_bytes()+b'WARNING: ThreadSanitizer: data race\n')
        with self.assertRaisesRegex(ValueError, 'wrong bounded-runtime raw outcome'):
            self.validate()

    def test_changed_coverage(self):
        p = self.folder / 'parallel-coverage.json'
        p.write_bytes(p.read_bytes()+b'\n')
        with self.assertRaisesRegex(ValueError, 'changed bounded-runtime coverage evidence'):
            self.validate()


class DispatchEvidence(unittest.TestCase):
    def setUp(self):
        folder = ROOT / 'metrics/verification'
        self.rows = [json.loads(line) for line in
                     (folder / 'parallel-dispatch.jsonl').read_text().splitlines()]

    def test_complete_dispatch(self):
        header, table = metrics.dispatch_table(self.rows)
        self.assertEqual(len(table), 2+len(header['extents'])*len(header['workers']))

    def test_missing_sample(self):
        with self.assertRaisesRegex(ValueError, 'missing or extra dispatch observations'):
            metrics.dispatch_table(self.rows[:-1])

    def test_reordered_round(self):
        self.rows[1], self.rows[2] = self.rows[2], self.rows[1]
        with self.assertRaisesRegex(ValueError, 'wrong dispatch observation order'):
            metrics.dispatch_table(self.rows)

    def test_changed_source(self):
        self.rows[0]['source_hashes']['runtime/axiom_parallel.c'] = '0'*64
        with self.assertRaisesRegex(ValueError, 'wrong dispatch provenance'):
            metrics.dispatch_table(self.rows)

    def test_setup_fallback(self):
        row = next(r for r in self.rows[1:] if r['requested_workers'] > 1)
        row['actual_workers'] = 1
        with self.assertRaisesRegex(ValueError, 'wrong dispatch output or setup fallback'):
            metrics.dispatch_table(self.rows)

    def test_wrong_checksum_even_in_raw_output(self):
        row = self.rows[-1]
        row['checksum'] += 1
        raw = row['raw_stdout'].splitlines()
        raw[-1] = str(row['checksum'])
        row['raw_stdout'] = '\n'.join(raw)+'\n'
        with self.assertRaisesRegex(ValueError, 'wrong dispatch output or setup fallback'):
            metrics.dispatch_table(self.rows)

    def test_impossible_timer(self):
        row = self.rows[-1]
        row['wall_ns'] = 1
        with self.assertRaisesRegex(ValueError, 'invalid dispatch timing'):
            metrics.dispatch_table(self.rows)

    def test_numerical_race_record(self):
        folder = ROOT / 'metrics/verification'
        record = json.loads((folder / 'parallel-dispatch-tsan.json').read_text())
        raw = (folder / 'parallel-dispatch-tsan.log').read_bytes()
        metrics.validate_dispatch_race(record, raw)
        with self.assertRaisesRegex(ValueError, 'changed numerical dispatch race outcome'):
            metrics.validate_dispatch_race(record, raw+b'WARNING: ThreadSanitizer: data race\n')
        record['returncode'] = 1
        with self.assertRaisesRegex(ValueError, 'wrong or failed numerical dispatch race check'):
            metrics.validate_dispatch_race(record, raw)


class CompiledParallelEvidence(unittest.TestCase):
    def setUp(self):
        self.rows = [json.loads(line) for line in
                     (ROOT / 'metrics/verification/compiled-parallel.jsonl').read_text().splitlines()]

    def test_complete(self):
        header, table = metrics.compiled_parallel_table(self.rows)
        self.assertEqual(len(table), 2 + len(header['extents']) * len(header['workers']))

    def test_missing_sample(self):
        with self.assertRaisesRegex(ValueError, 'missing or extra compiled parallel records'):
            metrics.compiled_parallel_table(self.rows[:-1])

    def test_reordered_sample(self):
        self.rows[2], self.rows[3] = self.rows[3], self.rows[2]
        with self.assertRaisesRegex(ValueError, 'wrong compiled parallel sample order'):
            metrics.compiled_parallel_table(self.rows)

    def test_changed_source(self):
        self.rows[0]['source_hashes']['src/irgen/lower.cpp'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'wrong compiled parallel provenance'):
            metrics.compiled_parallel_table(self.rows)

    def test_changed_measured_parent(self):
        self.rows[0]['revision'] = '0' * 40
        with self.assertRaisesRegex(ValueError, 'wrong compiled parallel provenance'):
            metrics.compiled_parallel_table(self.rows)

    def test_wrong_output(self):
        self.rows[-1]['output_sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'wrong compiled parallel output or executable'):
            metrics.compiled_parallel_table(self.rows)

    def test_changed_raw_timing(self):
        self.rows[-1]['raw_timing_lines'] += '0\n'
        with self.assertRaisesRegex(ValueError, 'changed compiled parallel raw output'):
            metrics.compiled_parallel_table(self.rows)

    def test_wrong_checksum_even_with_matching_digest(self):
        from measure_compiled_parallel import expected
        row = self.rows[-1]
        _, output = expected(row['n'])
        lines = row['raw_timing_lines'].splitlines(keepends=True)
        lines[-1] = '0\n'
        row['raw_timing_lines'] = ''.join(lines)
        row['raw_stdout_sha256'] = hashlib.sha256(row['raw_timing_lines'].encode() + output).hexdigest()
        with self.assertRaisesRegex(ValueError, 'wrong compiled parallel verification'):
            metrics.compiled_parallel_table(self.rows)

    def test_impossible_time(self):
        self.rows[-1]['wall_ns'] = 1
        with self.assertRaisesRegex(ValueError, 'invalid compiled parallel timing'):
            metrics.compiled_parallel_table(self.rows)


class CompiledRaceEvidence(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / 'race'
        shutil.copytree(ROOT / 'metrics/verification/compiled-parallel-race', self.folder)
        self.case = self.folder / '257-2-o0.json'
        self.record = json.loads(self.case.read_text())

    def validate(self):
        return metrics.validate_codegen_race(self.folder)

    def replace(self):
        self.case.write_text(json.dumps(self.record))

    def test_complete(self):
        self.assertEqual(self.validate(), (4, 257 + 3 * 8193))

    def test_changed_historical_source(self):
        path = self.folder / 'header.json'
        header = json.loads(path.read_text())
        header['source_hashes']['src/driver/main.cpp'] = '0' * 64
        path.write_text(json.dumps(header))
        with self.assertRaisesRegex(ValueError, 'wrong compiled race provenance'):
            self.validate()

    def test_missing_case(self):
        self.case.unlink()
        with self.assertRaisesRegex(ValueError, 'wrong compiled race evidence inventory'):
            self.validate()

    def test_missing_instrumentation_even_with_matching_digest(self):
        self.record['callback_ir'] = self.record['callback_ir'].replace('__tsan_read', '__absent_read')
        self.record['callback_sha256'] = hashlib.sha256(self.record['callback_ir'].encode()).hexdigest()
        self.replace()
        with self.assertRaisesRegex(ValueError, 'callback memory access was not TSan-instrumented'):
            self.validate()

    def test_failed_race_run(self):
        self.record['returncode'] = 1
        self.replace()
        with self.assertRaisesRegex(ValueError, 'failed compiled race run'):
            self.validate()

    def test_wrong_instrumented_output(self):
        self.record['output'] += '0\n'
        self.record['output_sha256'] = hashlib.sha256(self.record['output'].encode()).hexdigest()
        self.replace()
        with self.assertRaisesRegex(ValueError, 'wrong instrumented native output'):
            self.validate()


class PlaygroundEvidence(unittest.TestCase):
    def setUp(self):
        folder = ROOT / 'metrics/verification'
        self.record = json.loads((folder / 'playground-browser.json').read_text())
        self.raw = (folder / 'playground-browser.log').read_bytes()

    def test_complete(self):
        metrics.validate_playground(self.record,self.raw)

    def test_failed_workflow(self):
        self.record['returncode'] = 1
        with self.assertRaisesRegex(ValueError,'wrong local playground browser evidence'):
            metrics.validate_playground(self.record,self.raw)

    def test_missing_browser_check(self):
        raw = self.raw.splitlines(keepends=True)
        raw = b''.join(raw[:-1])
        self.record['log_sha256'] = hashlib.sha256(raw).hexdigest()
        with self.assertRaisesRegex(ValueError,'incomplete or unexpected browser workflow output'):
            metrics.validate_playground(self.record,raw)

    def test_changed_source(self):
        self.record['source_hashes']['playground/app.js'] = '0'*64
        with self.assertRaisesRegex(ValueError,'wrong local playground browser evidence'):
            metrics.validate_playground(self.record,self.raw)


class PlaygroundUnrollEvidence(unittest.TestCase):
    def setUp(self):
        folder = ROOT / 'metrics/verification'
        self.record = json.loads((folder / 'playground-unroll-browser.json').read_text())
        self.raw = (folder / 'playground-unroll-browser.log').read_bytes()

    def test_complete(self):
        metrics.validate_playground(self.record, self.raw)

    def test_missing_unroll_workflow(self):
        raw = b''.join(self.raw.splitlines(keepends=True)[:-1])
        self.record['log_sha256'] = hashlib.sha256(raw).hexdigest()
        with self.assertRaisesRegex(ValueError,'incomplete unroll browser workflow output'):
            metrics.validate_playground(self.record, raw)

    def test_tampered_source_hash(self):
        self.record['source_hashes']['playground/app.js'] = '0'*64
        with self.assertRaisesRegex(ValueError,'wrong local playground browser evidence'):
            metrics.validate_playground(self.record,self.raw)

    def test_bad_schema(self):
        for schema in (5, True):
            with self.subTest(schema=schema):
                self.record['schema'] = schema
                with self.assertRaisesRegex(ValueError,'wrong local playground browser evidence'):
                    metrics.validate_playground(self.record,self.raw)


class PlaygroundSlpEvidence(unittest.TestCase):
    def setUp(self):
        folder=ROOT/'metrics/verification'
        self.record=json.loads((folder/'playground-slp-browser.json').read_text())
        self.raw=(folder/'playground-slp-browser.log').read_bytes()

    def test_complete(self):
        metrics.validate_playground(self.record,self.raw)

    def test_missing_slp_workflow(self):
        raw=b''.join(self.raw.splitlines(keepends=True)[:-1])
        self.record['log_sha256']=hashlib.sha256(raw).hexdigest()
        with self.assertRaisesRegex(ValueError,'incomplete SLP browser workflow output'):
            metrics.validate_playground(self.record,raw)

    def test_tampered_viewer_or_example(self):
        for path in ('playground/app.js','examples/matvec.ax'):
            self.record['source_hashes'][path]='0'*64
            with self.subTest(path=path),self.assertRaisesRegex(ValueError,'wrong local playground browser evidence'):
                metrics.validate_playground(self.record,self.raw)


class PlaygroundRemarksEvidence(unittest.TestCase):
    def setUp(self):
        folder=ROOT/'metrics/verification'
        self.record=json.loads((folder/'playground-remarks-browser.json').read_text())
        self.raw=(folder/'playground-remarks-browser.log').read_bytes()

    def test_complete(self):
        metrics.validate_playground(self.record,self.raw)

    def test_missing_located_workflow(self):
        raw=b''.join(self.raw.splitlines(keepends=True)[:-1])
        self.record['log_sha256']=hashlib.sha256(raw).hexdigest()
        with self.assertRaisesRegex(ValueError,'incomplete remarks browser workflow output'):
            metrics.validate_playground(self.record,raw)

    def test_changed_source(self):
        self.record['source_hashes']['playground/server.py']='0'*64
        with self.assertRaisesRegex(ValueError,'wrong local playground browser evidence'):
            metrics.validate_playground(self.record,self.raw)


class PlaygroundCleanEvidence(unittest.TestCase):
    def setUp(self):
        self.record=json.loads((ROOT/'metrics/verification/playground-slp-clean-20270101-late-cleanup.json').read_text())

    def test_complete(self):
        metrics.validate_clean_playground(self.record,ROOT)

    def test_changed_source_or_output(self):
        self.record['source_hashes']['playground/server.py']='0'*64
        with self.assertRaisesRegex(ValueError,'wrong clean playground evidence'):
            metrics.validate_clean_playground(self.record,ROOT)
        self.record['stdout']='wrong'
        with self.assertRaisesRegex(ValueError,'wrong clean playground evidence'):
            metrics.validate_clean_playground(self.record,ROOT)

    def test_missing_variance(self):
        self.record['examples'].remove('variance')
        with self.assertRaisesRegex(ValueError,'wrong clean playground evidence'):
            metrics.validate_clean_playground(self.record,ROOT)

    def test_changed_variance_oracle(self):
        self.record['variance_stdout']='1000000000004\n0\n'
        with self.assertRaisesRegex(ValueError,'wrong clean playground evidence'):
            metrics.validate_clean_playground(self.record,ROOT)


class GeneratedParallelEvidence(unittest.TestCase):
    def setUp(self):
        self.rows = [json.loads(line) for line in
                     (ROOT/'metrics/verification/parallel-generated.jsonl').read_text().splitlines()]

    def test_complete(self):
        self.assertEqual(metrics.validate_parallel_generated(self.rows),(56,5,20,6))

    def test_missing_program(self):
        with self.assertRaisesRegex(ValueError,'incomplete generated parallel observations'):
            metrics.validate_parallel_generated(self.rows[:-1])

    def test_wrong_source(self):
        self.rows[-1]['source_sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'wrong generated parallel program identity'):
            metrics.validate_parallel_generated(self.rows)

    def test_wrong_outlining(self):
        self.rows[-1]['outlined']=True
        with self.assertRaisesRegex(ValueError,'wrong generated parallel legality or diagnostic'):
            metrics.validate_parallel_generated(self.rows)

    def test_missing_mode(self):
        self.rows[-1]['modes'].pop()
        with self.assertRaisesRegex(ValueError,'wrong generated parallel mode inventory'):
            metrics.validate_parallel_generated(self.rows)

    def test_wrong_exit_code(self):
        self.rows[-1]['modes'][0]['returncode']=0
        with self.assertRaisesRegex(ValueError,'wrong generated parallel native outcome'):
            metrics.validate_parallel_generated(self.rows)

    def test_changed_output(self):
        self.rows[1]['modes'][0]['stdout_sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'wrong generated parallel native outcome'):
            metrics.validate_parallel_generated(self.rows)


class TestIdentityEvidence(unittest.TestCase):
    def setUp(self):
        import test_inventory
        self.verify = test_inventory.verify_snapshot
        self.record = json.loads((ROOT/'metrics/test-inventory.json').read_text())

    def test_complete(self):
        self.assertEqual(self.verify(self.record, ROOT), len(self.record['entries']))

    def test_count_and_duplicate_rejected(self):
        self.record['unique_test_identities'] += 1
        with self.assertRaisesRegex(ValueError,'saved identities differ'):
            self.verify(self.record, ROOT)
        self.record['entries'].append(self.record['entries'][0])
        with self.assertRaisesRegex(ValueError,'saved identities differ'):
            self.verify(self.record, ROOT)


class NativeLinkEvidence(unittest.TestCase):
    def setUp(self):
        self.record = json.loads((ROOT/'metrics/verification/native-link-regression.json').read_text())
        self.detail = (ROOT/'metrics/verification/release-detail.log').read_text()

    def check(self):
        metrics.validate_native_link(self.record, self.detail, ROOT)

    def test_complete(self):
        self.check()

    def test_wrong_red_disposition(self):
        self.record['baseline_run']['returncode'] = 0
        with self.assertRaisesRegex(ValueError, 'native link regression'):
            self.check()

    def test_wrong_green_source(self):
        self.record['test_sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'native link regression'):
            self.check()

    def test_binary_replay(self):
        record = json.loads((ROOT/'metrics/verification/native-link-binary-replay.json').read_text())
        metrics.validate_native_link_binary(record, self.record, ROOT)
        record['results'][0]['candidate']['sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'native link binary replay'):
            metrics.validate_native_link_binary(record, self.record, ROOT)

    def test_missing_actual_release_execution(self):
        with self.assertRaisesRegex(ValueError, 'native link regression'):
            metrics.validate_native_link(self.record, '', ROOT)

class NamedArtifactEvidence(unittest.TestCase):
    def setUp(self):
        self.record = json.loads((ROOT/'metrics/verification/named-artifact-regression.json').read_text())
        self.detail = (ROOT/'metrics/verification/release-detail.log').read_text()

    def test_complete(self):
        self.assertEqual(metrics.validate_named_artifacts(self.record, self.detail, ROOT), 24)

    def test_failed_candidate_write_preservation(self):
        row = next(r for r in self.record['observations']
                   if r['compiler'] == 'candidate' and r['scenario'] == 'file-size-limit')
        row['preserved'] = False
        with self.assertRaisesRegex(ValueError, 'output preservation'):
            metrics.validate_named_artifacts(self.record, self.detail, ROOT)

    def test_timeout_is_not_success(self):
        row = next(r for r in self.record['observations']
                   if r['compiler'] == 'baseline' and r['scenario'] == 'fifo')
        row['returncode'] = 0
        with self.assertRaisesRegex(ValueError, 'interrupted FIFO'):
            metrics.validate_named_artifacts(self.record, self.detail, ROOT)

    def test_missing_release_run(self):
        with self.assertRaisesRegex(ValueError, 'green run'):
            metrics.validate_named_artifacts(self.record, '', ROOT)

    def test_private_permissions(self):
        row = next(r for r in self.record['observations']
                   if r['scenario'] == 'private-permissions')
        row['mode_after'] = 0o644
        with self.assertRaisesRegex(ValueError, 'private output permissions'):
            metrics.validate_named_artifacts(self.record, self.detail, ROOT)

    def test_exact_artifact_replay(self):
        replay = json.loads((ROOT/'metrics/verification/named-artifact-binary-replay.json').read_text())
        self.assertEqual(metrics.validate_artifact_replay(replay, self.record, ROOT), 72)
        replay['observations'][0]['candidate']['sha256'] = '0'*64
        with self.assertRaisesRegex(ValueError, 'artifact identity'):
            metrics.validate_artifact_replay(replay, self.record, ROOT)

    def test_duplicate_observation(self):
        self.record['observations'][-1] = self.record['observations'][0]
        with self.assertRaisesRegex(ValueError, 'scenario inventory'):
            metrics.validate_named_artifacts(self.record, self.detail, ROOT)



class SourcePathEvidence(unittest.TestCase):
    def setUp(self):
        self.record = json.loads((ROOT/'metrics/verification/input-path-regression.json').read_text())
        self.detail = (ROOT/'metrics/verification/release-detail.log').read_text()

    def check(self):
        return metrics.validate_source_paths(self.record, self.detail, ROOT)

    def test_complete(self):
        self.assertEqual(self.check(), (42, 6))

    def test_timeout_is_not_success(self):
        row = next(row for row in self.record['observations'] if row['timed_out'])
        row['returncode'] = 0
        with self.assertRaisesRegex(ValueError, 'interrupted run'):
            self.check()

    def test_failed_emission_preserves_output(self):
        row = next(row for row in self.record['observations']
                   if row['compiler'] == 'candidate' and row['path'] == 'fifo')
        row['output_preserved'] = False
        with self.assertRaisesRegex(ValueError, 'output/source preservation'):
            self.check()

    def test_valid_artifact_divergence(self):
        row = next(row for row in self.record['observations']
                   if row['compiler'] == 'candidate' and row['path'] == 'source.ax'
                   and row['args'][0] == '--emit-llvm')
        row['output_sha256'] = '0'*64
        with self.assertRaisesRegex(ValueError, 'valid input changed'):
            self.check()

    def test_requires_actual_release_execution(self):
        with self.assertRaisesRegex(ValueError, 'green run'):
            metrics.validate_source_paths(self.record, '', ROOT)



class StdoutIdentityEvidence(unittest.TestCase):
    def setUp(self):
        self.record = json.loads((ROOT/'metrics/verification/stdout-identity-regression.json').read_text())
        self.detail = (ROOT/'metrics/verification/release-detail.log').read_text()

    def check(self):
        return metrics.validate_stdout_identity(self.record, self.detail, ROOT)

    def test_complete(self):
        self.assertEqual(self.check(), (20, 18, 4))

    def test_false_rejection_not_success(self):
        row = next(row for row in self.record['observations']
                   if row['compiler'] == 'baseline' and row['dash_alias'])
        row['returncode'] = 0
        with self.assertRaisesRegex(ValueError, 'false identity rejection'):
            self.check()

    def test_changed_stream_bytes(self):
        row = next(row for row in self.record['observations']
                   if row['compiler'] == 'candidate' and row['dash_alias'])
        row['stream_sha256'] = '0'*64
        with self.assertRaisesRegex(ValueError, 'stream bytes changed'):
            self.check()

    def test_named_alias_must_stay_protected(self):
        self.record['named_alias_observations'][-1]['source_preserved'] = False
        with self.assertRaisesRegex(ValueError, 'named source protection'):
            self.check()

    def test_stream_write_failure_still_reported(self):
        self.record['stream_error_observations'][-1]['returncode'] = 0
        with self.assertRaisesRegex(ValueError, 'stream error diagnostic'):
            self.check()

    def test_requires_actual_release_execution(self):
        with self.assertRaisesRegex(ValueError, 'green run'):
            metrics.validate_stdout_identity(self.record, '', ROOT)



class ObjectStreamEvidence(unittest.TestCase):
    def setUp(self):
        self.record = json.loads((ROOT/'metrics/verification/object-stream-regression.json').read_text())
        self.detail = (ROOT/'metrics/verification/release-detail.log').read_text()

    def check(self):
        return metrics.validate_object_stream(self.record, self.detail, ROOT)

    def test_complete(self):
        self.assertEqual(self.check(), (40, 32, 16, 2))

    def test_missing_row(self):
        self.record['rows'].pop()
        with self.assertRaisesRegex(ValueError, 'observation inventory'):
            self.check()

    def test_mismatched_bytes(self):
        row = next(r for r in self.record['rows'] if r.get('revision')=='candidate' and r['stream']=='pipe')
        row['sha256']='0'*64
        with self.assertRaisesRegex(ValueError, 'byte comparison'):
            self.check()

    def test_silent_baseline_mismatch(self):
        row = next(r for r in self.record['rows'] if r.get('revision')=='baseline' and r['stream']=='append-prefix')
        row['returncode']=1
        with self.assertRaisesRegex(ValueError, 'baseline silent corruption'):
            self.check()

    def test_enospc_cannot_succeed(self):
        row = next(r for r in self.record['rows'] if r['stream']=='full')
        row['returncode']=0
        with self.assertRaisesRegex(ValueError, 'ENOSPC disposition'):
            self.check()

    def test_linked_result(self):
        row = next(r for r in self.record['rows'] if r['stream']=='linked-pipe')
        row['stdout']='unexpected\n'
        with self.assertRaisesRegex(ValueError, 'linked object or expected program output'):
            self.check()

    def test_requires_actual_release_execution(self):
        with self.assertRaisesRegex(ValueError, 'green test'):
            metrics.validate_object_stream(self.record, '', ROOT)


class DumpOutputEvidence(unittest.TestCase):
    def setUp(self):
        self.record = json.loads((ROOT/'metrics/verification/dump-output-regression.json').read_text())
        self.detail = (ROOT/'metrics/verification/release-detail.log').read_text()

    def check(self):
        return metrics.validate_dump_output(self.record, self.detail, ROOT)

    def test_complete(self):
        self.assertEqual(self.check(), (44, 9, 9))

    def test_missing_row(self):
        self.record['rows'].pop()
        with self.assertRaisesRegex(ValueError, 'observation inventory'):
            self.check()

    def test_changed_stream_bytes(self):
        row = next(r for r in self.record['rows'] if r['compiler']=='candidate' and r['destination']=='pipe')
        row['stdout_sha256']='0'*64
        with self.assertRaisesRegex(ValueError, 'ordinary bytes changed'):
            self.check()

    def test_false_success_not_allowed(self):
        row = next(r for r in self.record['rows'] if r['compiler']=='candidate' and r['destination']=='full')
        row['returncode']=0
        with self.assertRaisesRegex(ValueError, 'write error'):
            self.check()

    def test_silent_check(self):
        row = next(r for r in self.record['rows'] if r['case']=='check')
        row['returncode']=1
        with self.assertRaisesRegex(ValueError, 'silent check'):
            self.check()

    def test_diagnostic_precedence(self):
        row = next(r for r in self.record['rows'] if r['case']=='invalid')
        row['stderr']='axc: cannot write output\n'
        with self.assertRaisesRegex(ValueError, 'source diagnostic'):
            self.check()

    def test_requires_actual_release_execution(self):
        with self.assertRaisesRegex(ValueError, 'candidate green test'):
            metrics.validate_dump_output(self.record, '', ROOT)


class NativeModeEvidence(unittest.TestCase):
    def setUp(self):
        self.record = json.loads((ROOT/'metrics/verification/native-mode-regression.json').read_text())
        self.detail = (ROOT/'metrics/verification/release-detail.log').read_text()

    def check(self):
        return metrics.validate_native_mode(self.record, self.detail, ROOT)

    def test_complete(self):
        self.assertEqual(self.check(), 24)

    def test_bad_permission(self):
        self.record['candidate_run']['stdout'] = self.record['candidate_run']['stdout'].replace(
            'previous=700 fresh=755 replacement=700',
            'previous=700 fresh=755 replacement=755', 1)
        with self.assertRaisesRegex(ValueError, 'replacement permission ceiling'):
            self.check()

    def test_wrong_fresh_mode(self):
        self.record['candidate_run']['stdout'] = self.record['candidate_run']['stdout'].replace(
            'umask=077 previous=700 fresh=700', 'umask=077 previous=700 fresh=755', 1)
        with self.assertRaisesRegex(ValueError, 'fresh mode or umask'):
            self.check()

    def test_wrong_baseline_disposition(self):
        self.record['baseline_run']['returncode'] = 0
        with self.assertRaisesRegex(ValueError, 'missing real baseline broadening'):
            self.check()

    def test_release_evidence_required(self):
        self.detail = ''
        with self.assertRaisesRegex(ValueError, 'release execution'):
            self.check()

    def test_binary_replay(self):
        record = json.loads((ROOT/'metrics/verification/native-mode-binary-replay.json').read_text())
        metrics.validate_native_link_binary(record, self.record, ROOT)
        record['results'][0]['candidate']['sha256'] = '0'*64
        with self.assertRaisesRegex(ValueError, 'native link binary replay'):
            metrics.validate_native_link_binary(record, self.record, ROOT)


class FloatEdgeEvidence(unittest.TestCase):
    def setUp(self):
        self.record = json.loads((ROOT/'metrics/verification/float-edges.json').read_text())
        self.detail = (ROOT/'metrics/verification/release-detail.log').read_text()

    def check(self):
        return metrics.validate_float_edges(self.record, self.detail, ROOT)

    def test_complete(self):
        self.assertEqual(self.check(), (4,112))

    def test_missing_level(self):
        self.record['rows'].pop()
        with self.assertRaisesRegex(ValueError, 'observation inventory'):
            self.check()

    def test_duplicate_route(self):
        self.record['rows'][1] = self.record['rows'][0]
        with self.assertRaisesRegex(ValueError, 'wrong source, route or exact result'):
            self.check()

    def test_wrong_rounding(self):
        self.record['rows'][0]['stdout'] = self.record['rows'][0]['stdout'].replace('true','false',1)
        with self.assertRaisesRegex(ValueError, 'wrong source, route or exact result'):
            self.check()

    def test_no_live_execution(self):
        self.detail=''
        with self.assertRaisesRegex(ValueError, 'live release results'):
            self.check()


from stencil_profitability_checks import Replay as StencilProfitabilityEvidence
from frontend_boundary_checks import FrontendBoundaryEvidence
from literal_path_checks import LiteralPathEvidence
from heap_boundary_checks import HeapBoundaryEvidence
from variance_evidence_checks import VarianceEvidence
from playground_http_evidence_checks import PlaygroundHttpEvidence


from long_expression_evidence_checks import LongExpressionEvidence
from right_expression_evidence_checks import RightExpressionEvidence
from playground_grouped_evidence_checks import GroupedBrowserEvidence
from playground_coordinates_evidence_checks import CoordinateBrowserEvidence
from playground_scroll_evidence_checks import ScrollBrowserEvidence
from playground_layout_evidence_checks import LayoutBrowserEvidence
from playground_download_evidence_checks import DownloadBrowserEvidence
from playground_variance_evidence_checks import VarianceViewerEvidence
from launcher_path_evidence_checks import LauncherPathEvidence
from range_bounds_evidence_checks import RangeBoundsEvidence
from range_fuzz_checks import RangeFuzzEvidence
from defect_evidence_checks import DefectEvidence
from parallel_float_evidence_checks import ParallelFloatEvidence
from parallel_schedule_evidence_checks import ParallelScheduleEvidence
from parallel_composed_evidence_checks import ParallelComposedEvidence
from parallel_composed_race_checks import ParallelComposedRaceEvidence
from parallel_generated_composed_checks import ParallelGeneratedComposedEvidence
from parallel_generated_race_checks import ParallelGeneratedRaceEvidence
from parallel_multi_dispatch_checks import ParallelMultiDispatchEvidence
from parallel_multi_dispatch_race_checks import ParallelMultiDispatchRaceEvidence
from parallel_o2_evidence_checks import ParallelO2Evidence
from parallel_recursive_checks import ParallelRecursiveEvidence
from parallel_inspection_checks import ParallelInspectionEvidence
from playground_parallel_evidence_checks import ParallelViewerEvidence
from saxpy_checked_evidence_checks import CheckedCompositionEvidence
from saxpy_late_cleanup_checks import LateCleanupEvidence
from late_cleanup_breadth_checks import LateCleanupBreadthEvidence
from matvec_schedule_evidence_checks import MatvecScheduleEvidence
from matvec_target_evidence_checks import MatvecTargetEvidence
from compiled_team_evidence_checks import CompiledTeamEvidence
from array_rse_composed_checks import ComposedArrayRSEEvidence
from array_rse_composed_o2_checks import O2ComposedRSEEvidence


if __name__ == '__main__':
    unittest.main()
