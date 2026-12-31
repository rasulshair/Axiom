"""Audit campaign accounting with copies of actual libFuzzer records."""
from copy import deepcopy
import gzip
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from collect_metrics import fuzz_campaigns, validate_array_replay


class Campaigns(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.folder = Path(work.name)
        for kind in ('lexer', 'parser', 'frontend'):
            for suffix in ('json', 'log.gz'):
                name = f'fuzz-{kind}.{suffix}'
                shutil.copyfile(ROOT / 'metrics' / name, self.folder / name)
        self.path = self.folder / 'fuzz-frontend.json'
        self.raw = gzip.decompress(self.path.with_suffix('.log.gz').read_bytes())
        self.run = json.loads(self.path.read_text())

    def test_legacy(self):
        self.assertEqual(len(fuzz_campaigns(self.folder)), 3)

    def test_logic_inputs(self):
        self.check_generated('fuzz-logic-20261216T111813Z', 128)

    def test_flow_inputs(self):
        self.check_generated('fuzz-flow-20261216T115912Z', 16)

    def test_execute_inputs(self):
        self.check_generated('fuzz-execute-20261217T102844Z', 16)

    def test_pruned_execute_inputs(self):
        self.check_generated('fuzz-execute-20261217T105050Z', 16)

    def test_array_inputs(self):
        self.check_generated('fuzz-array-20261217T112106Z', 16)

    def test_array_rse_inputs(self):
        records = sorted((ROOT / 'metrics').glob('fuzz-arrayrse-*.json'))
        self.assertTrue(records, 'missing initialization-store campaign')
        path = records[-1]
        self.check_generated(path.stem, 8)
        copy = self.folder / path.name
        actual = json.loads(path.read_text())
        for field in ('seeds', 'source_sha256', 'compiler_revision', 'binary_sha256'):
            with self.subTest(field=field):
                run = deepcopy(actual)
                if field == 'seeds':
                    run[field]['seed-0'] = '00'
                elif field == 'source_sha256':
                    del run[field]['src/ir/array_rse.cpp']
                else:
                    run[field] = 'bad'
                copy.write_text(json.dumps(run))
                with self.assertRaisesRegex(ValueError, 'inconsistent'):
                    fuzz_campaigns(self.folder)

    def test_parallel_proof_inputs(self):
        records = sorted((ROOT / 'metrics').glob('fuzz-parallel-*.json'))
        self.assertTrue(records, 'missing parallel proof campaign')
        path = records[-1]
        self.check_generated(path.stem, 5)
        actual = json.loads(path.read_text())
        copy = self.folder / path.name
        for field in ('seeds','source_sha256','binary_sha256','compiler_revision','ubsan'):
            with self.subTest(field=field):
                altered = deepcopy(actual)
                if field == 'seeds':
                    altered[field]['seed-17'] = '00'
                elif field == 'source_sha256':
                    del altered[field]['src/ir/parallel.cpp']
                else:
                    altered[field] = 'bad'
                copy.write_text(json.dumps(altered))
                with self.assertRaisesRegex(ValueError, 'inconsistent'):
                    fuzz_campaigns(self.folder)

    def test_parallel_proof_replay(self):
        folder = ROOT / 'metrics' / 'verification'
        record = json.loads((folder / 'parallel-proof-corpus-replay.json').read_text())
        campaign = json.loads((ROOT / 'metrics' / ('fuzz-' + record['campaign'] + '.json')).read_text())
        archive = (folder / 'parallel-proof-corpus.tar.gz').read_bytes()
        log = gzip.decompress((folder / 'parallel-proof-corpus-replay.log.gz').read_bytes())
        self.assertEqual(validate_array_replay(campaign, record, archive, log, kind='parallel'),
                         (record['corpus_files'], record['executions']))
        for field, value in (('included_in_campaign_totals', True),
                             ('binary_sha256', '0' * 64), ('executions', record['executions'] + 1),
                             ('asan', 'detect_leaks=1')):
            with self.subTest(field=field):
                modified = deepcopy(record)
                modified[field] = value
                with self.assertRaises(ValueError):
                    validate_array_replay(campaign, modified, archive, log, kind='parallel')
        with self.assertRaises(ValueError):
            validate_array_replay(campaign, record, archive + b'x', log, kind='parallel')

    def test_initialization_proof_replay(self):
        folder = ROOT / 'metrics' / 'verification'
        record = json.loads((folder / 'array-rse-corpus-replay.json').read_text())
        campaign = json.loads((ROOT / 'metrics' / ('fuzz-' + record['campaign'] + '.json')).read_text())
        archive = (folder / 'array-rse-corpus.tar.gz').read_bytes()
        log = gzip.decompress((folder / 'array-rse-corpus-replay.log.gz').read_bytes())
        self.assertEqual(validate_array_replay(campaign, record, archive, log, kind='arrayrse'),
                         (record['corpus_files'], record['executions']))
        for field, value in (('included_in_campaign_totals', True),
                             ('binary_sha256', '0' * 64), ('executions', record['executions'] + 1)):
            with self.subTest(field=field):
                modified = deepcopy(record)
                modified[field] = value
                with self.assertRaises(ValueError):
                    validate_array_replay(campaign, modified, archive, log, kind='arrayrse')
        with self.assertRaises(ValueError):
            validate_array_replay(campaign, record, archive + b'x', log, kind='arrayrse')

    def check_generated(self, name, limit):
        path = self.folder / (name + '.json')
        for ext in ('.json', '.log.gz'):
            shutil.copyfile(ROOT / 'metrics' / (name + ext), path.with_suffix(ext))
        run = json.loads(path.read_text())
        campaigns = fuzz_campaigns(self.folder)
        self.assertEqual(campaigns[name.removeprefix('fuzz-')], run)
        self.assertEqual(len(campaigns), 4)
        for change in ('seed', 'length', 'override', 'corpus', 'directory'):
            with self.subTest(change=change):
                altered = deepcopy(run)
                cmd = altered['command']
                if change == 'seed':
                    altered['seed'] += 1
                elif change == 'length':
                    cmd[cmd.index(f'-max_len={limit}')] = '-max_len=4096'
                elif change == 'override':
                    cmd.append('-max_len=16')
                elif change == 'corpus':
                    cmd.append('tests/fuzz/corpus')
                else:
                    cmd[1] = 'build/another-corpus'
                path.write_text(json.dumps(altered))
                with self.assertRaisesRegex(ValueError, 'inconsistent'):
                    fuzz_campaigns(self.folder)

    def test_recompressed_duplicate(self):
        other = self.folder / 'fuzz-frontend-copy.json'
        shutil.copyfile(self.path, other)
        other.with_suffix('.log.gz').write_bytes(gzip.compress(self.raw, mtime=123))
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            fuzz_campaigns(self.folder)

    def test_unfinished(self):
        log = self.raw.split(b'Done ')[0]
        self.path.with_suffix('.log.gz').write_bytes(gzip.compress(log))
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            fuzz_campaigns(self.folder)

    def test_wrong_count(self):
        self.run['executions'] += 1
        self.path.write_text(json.dumps(self.run))
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            fuzz_campaigns(self.folder)

    def test_wrong_seed(self):
        self.run['seed'] = -1
        self.path.write_text(json.dumps(self.run))
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            fuzz_campaigns(self.folder)

    def test_wrong_target(self):
        self.run['command'][0] = 'build/fuzz/fuzz_lexer'
        self.path.write_text(json.dumps(self.run))
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            fuzz_campaigns(self.folder)

    def test_failed_run(self):
        self.run['returncode'] = 1
        self.path.write_text(json.dumps(self.run))
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            fuzz_campaigns(self.folder)

    def test_mixed_runs(self):
        self.path.with_suffix('.log.gz').write_bytes(gzip.compress(self.raw + self.raw))
        with self.assertRaisesRegex(ValueError, 'incomplete'):
            fuzz_campaigns(self.folder)


from frontend_boundary_checks import FrontendBoundaryEvidence
from range_fuzz_checks import RangeFuzzEvidence


if __name__ == '__main__':
    unittest.main()
