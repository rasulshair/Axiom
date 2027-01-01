"""Reject incomplete or contaminated post-unroll measurement archives."""
from copy import deepcopy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'bench'),str(ROOT/'scripts')]
from saxpy_late_cleanup_evidence import focus_loop, load, validate


class LateCleanupEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest=ROOT/'metrics/verification/saxpy-late-cleanup.json'
        cls.raw=load(cls.manifest)

    def check(self, data):
        return validate(data,ROOT)

    def test_complete(self):
        self.assertEqual(len(self.check(self.raw)),24)

    def test_focus(self):
        x=focus_loop(self.raw)
        self.assertEqual(x['late:checked']['packed_add'],x['clean:checked']['packed_add'])
        self.assertGreater(x['late:checked']['packed_multiply'],0)
        self.assertGreater(x['late:checked']['stack_operand_instructions'],0)
        self.assertEqual(x['clean:checked']['packed_multiply'],0)
        self.assertEqual(x['clean:checked']['stack_operand_instructions'],0)

    def reject(self, mutate, error):
        data=deepcopy(self.raw)
        mutate(data)
        with self.assertRaisesRegex(ValueError,error):self.check(data)

    def test_missing_output(self):
        self.reject(lambda d:d['observations'].pop(),'sample inventory')

    def test_wrong_output(self):
        self.reject(lambda d:d['observations'][0].update(stdout='0\n'),'full output')

    def test_reordered_round(self):
        def change(d):
            d['observations'][0],d['observations'][1]=d['observations'][1],d['observations'][0]
        self.reject(change,'sample inventory')

    def test_wrong_time(self):
        self.reject(lambda d:d['observations'][0].update(kernel_seconds='0'),'kernel time mismatch')

    def test_prior_schedule_mismatch(self):
        self.reject(lambda d:d['cases'][0]['unchanged'][0]['baseline'].update(asm_sha256='a'*64),'prior schedule changed')

    def test_prior_schedule_unlinked(self):
        def change(d):
            r=d['cases'][0]['unchanged'][0]
            r['baseline']['asm_sha256']=r['candidate']['asm_sha256']='a'*64
        self.reject(change,'prior schedule not matched')

    def test_missing_trap(self):
        self.reject(lambda d:d['cases'][0]['traps'].pop(),'checked trap inventory')

    def test_wrong_trap(self):
        self.reject(lambda d:d['cases'][0]['traps'][0].update(stdout=''),'checked trap outcome')

    def test_wrong_safety(self):
        self.reject(lambda d:d['cases'][0]['modes'][1]['flags'].append('--unchecked'),'mode flags')

    def test_corrupted_focus(self):
        self.reject(lambda d:d['cases'][4]['modes'][1].update(asm=''),'focus artifacts')

    def test_invalid_chunk(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/self.manifest.name
            manifest=json.loads(self.manifest.read_text())
            manifest['chunks'][0]['name']='../outside.json'
            p.write_text(json.dumps(manifest))
            with self.assertRaisesRegex(ValueError,'unexpected chunk path'):load(p)


if __name__=='__main__':unittest.main()
