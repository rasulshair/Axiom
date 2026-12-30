"""Reject incomplete or mislabeled observed-team benchmark records."""
import copy
import gzip
import json
from pathlib import Path
import sys
import zipfile
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from compiled_team_evidence import validate
from measure_compiled_team import parse


class CompiledTeamEvidence(unittest.TestCase):
    def setUp(self):
        self.rows=[json.loads(line) for line in (ROOT/'metrics/verification/compiled-team.jsonl').read_text().splitlines()]
        self.raw=ROOT/'metrics/verification/compiled-team-raw.zip'

    def reject(self,pattern):
        with self.assertRaisesRegex(ValueError,pattern):
            validate(self.rows,self.raw,ROOT)

    def first_parallel(self):
        return next(x for x in self.rows if x['kind']=='sample' and x['workers']>1)

    def test_complete(self):
        self.assertEqual(validate(self.rows,self.raw,ROOT),(8,32))

    def test_missing_sample(self):
        self.rows.pop()
        self.reject('observation')

    def test_duplicate_sample(self):
        self.rows.append(copy.deepcopy(self.rows[-1]))
        self.reject('observation')

    def test_wrong_route(self):
        self.rows[0]['flags'].remove('--ir-slp')
        self.reject('protocol')

    def test_wrong_install(self):
        self.rows[0]['installed_compiler_sha256']='0'*64
        self.reject('provenance')

    def test_wrong_source(self):
        self.rows[0]['source_hashes']['bench/cpp/compiled_team_observer.c']='0'*64
        self.reject('source provenance')

    def test_fallback_mislabeled(self):
        self.first_parallel()['team']['actual']=1
        self.reject('raw numerical, timing or lifecycle')

    def test_observed_fallback_is_not_timed_as_requested_workers(self):
        row=self.first_parallel()
        key=f"{row['n']}-{row['workers']}-{row['round']}"
        with zipfile.ZipFile(self.raw) as archive:
            raw=gzip.decompress(archive.read(key+'.stdout.gz'))
            reported=archive.read(key+'.stderr').decode()
        reported=reported.replace(f"actual={row['workers']}", 'actual=1')
        with self.assertRaisesRegex(ValueError,'unexpected fallback'):
            parse(raw,reported,row['n'],row['workers'],row['wall_ns'])

    def test_wrong_setup_time(self):
        self.first_parallel()['team']['setup_ns']+=1
        self.reject('raw numerical, timing or lifecycle')

    def test_wrong_teardown_time(self):
        self.first_parallel()['team']['teardown_ns']+=1
        self.reject('raw numerical, timing or lifecycle')

    def test_wrong_trial_value(self):
        self.first_parallel()['steady_seconds'][0]*=2
        self.reject('raw numerical, timing or lifecycle')

    def test_executable_changed(self):
        self.rows[-1]['binary_sha256']='0'*64
        self.reject('changed executable')

    def test_wrong_ir(self):
        self.first_parallel()['ir_sha256']='0'*64
        self.reject('IR fingerprint')

    def test_wrong_pin(self):
        self.rows[0]['host']['affinity'].pop()
        self.reject('pinned worker protocol')

    def test_corrupt_raw_ir(self):
        row=self.first_parallel()
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/'raw'
            folder.mkdir()
            with zipfile.ZipFile(self.raw) as archive:
                for name in archive.namelist():
                    (folder/name).write_bytes(archive.read(name))
            file=folder/f"{row['n']}-{row['workers']}.ll.gz"
            file.write_bytes(gzip.compress(gzip.decompress(file.read_bytes()).replace(
                b'@ax_team_run(',b'@invalid_run('),mtime=0))
            with self.assertRaisesRegex(ValueError,'actual dispatch IR'):
                validate(self.rows,folder,ROOT)

    def test_corrupt_raw_stdout(self):
        row=self.first_parallel()
        with tempfile.TemporaryDirectory() as tmp:
            folder=Path(tmp)/'raw'
            folder.mkdir()
            with zipfile.ZipFile(self.raw) as archive:
                for name in archive.namelist():
                    (folder/name).write_bytes(archive.read(name))
            key=f"{row['n']}-{row['workers']}-{row['round']}"
            file=folder/(key+'.stdout.gz')
            file.write_bytes(gzip.compress(gzip.decompress(file.read_bytes())+b'99\n',mtime=0))
            with self.assertRaisesRegex(ValueError,'output inventory'):
                validate(self.rows,folder,ROOT)

    def test_impossible_wall_time(self):
        self.first_parallel()['wall_ns']=1
        self.reject('kernel sample')


if __name__=='__main__':
    unittest.main()
