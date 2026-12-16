"""Replay archived samples in isolation. Reject bad evidence before publishing tables."""
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'bench'))
import run_bench


class TrialValidation(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(tmp.name)
        self.folder = Path('metrics/trials')
        shutil.copytree(ROOT / self.folder, self.folder)
        shutil.copytree(ROOT / 'bench/kernels', 'bench/kernels')
        self.outputs = [Path('metrics') / name for name in
                        ('bench.json', 'BENCHMARKS.md', 'RESULTS.md')]
        for output in self.outputs:
            output.write_text('last good report')

    def reject(self, filename, mutate):
        path = self.folder / filename
        trial = json.loads(path.read_text())
        mutate(trial)
        path.write_text(json.dumps(trial))
        with self.assertRaisesRegex(ValueError, filename):
            run_bench.combine(self.folder)
        for output in self.outputs:
            self.assertEqual(output.read_text(), 'last good report')

    def test_preserve_valid_results(self):
        run_bench.combine(self.folder)
        for output in self.outputs[:2]:
            self.assertEqual(output.read_bytes(), (ROOT / output).read_bytes())

    def test_failed_process(self):
        def fail_process(trial):
            trial['hyperfine']['exit_codes'][2] = 1
        self.reject('stencil-1024-numpy.json', fail_process)

    def test_missing_exit_code(self):
        self.reject('dot-1000000-python.json', lambda t: t['hyperfine']['exit_codes'].pop())

    def test_mislabeled_baseline(self):
        def use_numpy(trial):
            trial['hyperfine']['command'] = 'python3 bench/python/baseline.py numpy dot 1000000'
        self.reject('dot-1000000-python.json', use_numpy)

    def test_incompatible_host(self):
        self.reject('matmul-512-cpp.json', lambda t: t['host'].update(cpu='different CPU'))

    def test_missing_pin(self):
        self.reject('max-10000000-numpy.json', lambda t: t['host'].pop('core'))

    def test_native_core_changed(self):
        self.reject('sum-10000000-axiom.json', lambda t: t['host'].update(core=t['host']['core'] + 1))

    def test_missing_warmup(self):
        self.reject('matmul-128-cpp.json', lambda t: t.pop('warmup_seconds'))

    def test_mislabeled_unchecked(self):
        self.reject('sum-10000000-checked.json', lambda t: t['flags'].append('--unchecked'))

    def test_wrong_source(self):
        self.reject('saxpy-1000000-o2.json', lambda t: t.update(input_sha256='stale'))

    def test_inconsistent_statistics(self):
        self.reject('max-10000000-axiom.json', lambda t: t['kernel'].update(median_ms=1.0))

    def test_unpaired_samples(self):
        self.reject('matmul-512-o0.json', lambda t: t['kernel_seconds'].append(0.5))

    def test_nonfinite_sample(self):
        def invalidate_time(trial):
            trial['hyperfine']['times'][0] = float('nan')
        self.reject('matmul-256-axiom.json', invalidate_time)

    def test_divergent_answer(self):
        self.reject('dot-10000000-checked.json', lambda t: t.update(checksum=t['checksum'] + 1))


if __name__ == '__main__':
    unittest.main()
