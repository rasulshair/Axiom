"""Reject incomplete or corrupted short-width measurement evidence."""
from copy import deepcopy
import json
from pathlib import Path
import sys
import tempfile
import shutil
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'bench'),str(ROOT/'scripts')]
from saxpy_checked_evidence import validate, focus_loop
from saxpy_checked_composition import CASES
from saxpy_checked_archive import load, encoded


class CheckedCompositionEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest=ROOT/'metrics/verification/saxpy-checked-composition.json'
        cls.raw=load(cls.manifest)

    def check(self, raw):
        return validate(raw, ROOT)

    def test_complete(self):
        self.assertEqual(len(self.check(self.raw)), len(CASES)*2)

    def test_focus_backedge(self):
        rows=focus_loop(self.raw)
        self.assertEqual(rows['direct-checked']['packed_multiply'],0)
        self.assertEqual(rows['direct-checked']['packed_add'],rows['composed-checked']['packed_add'])
        self.assertGreater(rows['composed-checked']['packed_multiply'],0)
        self.assertGreater(rows['composed-checked']['packed_stack_stores'],0)

    def test_missing_sample(self):
        raw=deepcopy(self.raw)
        raw['observations'].pop()
        with self.assertRaisesRegex(ValueError,'sample inventory'):
            self.check(raw)

    def test_wrong_checked_flag(self):
        raw=deepcopy(self.raw)
        raw['cases'][0]['modes'][1]['flags'].append('--unchecked')
        with self.assertRaisesRegex(ValueError,'mode flags'):
            self.check(raw)

    def test_missing_checked_trap(self):
        raw=deepcopy(self.raw)
        raw['cases'][0]['traps'].pop()
        with self.assertRaisesRegex(ValueError,'checked trap inventory'):
            self.check(raw)

    def test_wrong_trap(self):
        raw=deepcopy(self.raw)
        raw['cases'][0]['traps'][0]['stderr']=''
        with self.assertRaisesRegex(ValueError,'checked trap outcome'):
            self.check(raw)

    def test_wrong_numerical_result(self):
        raw=deepcopy(self.raw)
        raw['observations'][0]['stdout']+='1\n'
        with self.assertRaisesRegex(ValueError,'full output'):
            self.check(raw)

    def test_wrong_timing(self):
        raw=deepcopy(self.raw)
        raw['observations'][0]['kernel_seconds']='0.001'
        with self.assertRaisesRegex(ValueError,'kernel time mismatch'):
            self.check(raw)

    def test_wrong_code_shape(self):
        raw=deepcopy(self.raw)
        raw['cases'][0]['modes'][0]['counts']['scalar_fadd']+=1
        with self.assertRaisesRegex(ValueError,'code shape'):
            self.check(raw)

    def test_corrupted_chunk(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/self.manifest.name
            shutil.copyfile(self.manifest,p)
            folder=p.with_suffix('')
            folder.mkdir()
            manifest=json.loads(p.read_bytes())
            first=manifest['chunks'][0]['files']['case']['name']
            (folder/first).write_bytes(b'corrupted')
            with self.assertRaisesRegex(ValueError,'chunk digest'):
                load(p)

    def test_invalid_chunk_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/self.manifest.name
            manifest=json.loads(self.manifest.read_bytes())
            manifest['chunks'][0]['files']['case']['name']='../other.json'
            p.write_bytes(encoded(manifest))
            with self.assertRaisesRegex(ValueError,'unexpected chunk path'):
                load(p)

    def test_raw_reconstruction_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/self.manifest.name
            shutil.copytree(self.manifest.with_suffix(''),p.with_suffix(''))
            manifest=json.loads(self.manifest.read_bytes())
            manifest['raw_json_sha256']='a'*64
            p.write_bytes(encoded(manifest))
            with self.assertRaisesRegex(ValueError,'reconstructed raw digest'):
                load(p)

    def test_duplicate_mode(self):
        raw=deepcopy(self.raw)
        raw['cases'][0]['modes'][-1]=raw['cases'][0]['modes'][0]
        with self.assertRaisesRegex(ValueError,'mode inventory'):
            self.check(raw)


if __name__=='__main__':
    unittest.main()
