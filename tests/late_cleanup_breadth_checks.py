"""Reject incomplete, reordered and inconsistent broad timing evidence."""
from copy import deepcopy
from pathlib import Path
import json
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'bench'),str(ROOT/'scripts')]
from late_cleanup_breadth_evidence import load,validate


class LateCleanupBreadthEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest=ROOT/'metrics/verification/late-cleanup-breadth.json'
        cls.raw=load(cls.manifest)

    def check(self,data):return validate(data,ROOT)

    def test_complete(self):
        self.assertEqual(len(self.check(self.raw)),32)

    def reject(self,mutate,error):
        x=deepcopy(self.raw);mutate(x)
        with self.assertRaisesRegex(ValueError,error):self.check(x)

    def test_wrong_oracle(self):
        self.reject(lambda d:d['cases'][0].update(actual_output='7\n'),'full output suffix')

    def test_bad_sample_hash(self):
        self.reject(lambda d:d['observations'][0].update(stdout_sha256='a'*64),'stdout hash/time')

    def test_missing_sample(self):
        self.reject(lambda d:d['observations'].pop(),'sample inventory')

    def test_swapped_sample(self):
        def change(d):
            d['observations'][0],d['observations'][1]=d['observations'][1],d['observations'][0]
        self.reject(change,'sample inventory')

    def test_wrong_elapsed(self):
        self.reject(lambda d:d['observations'][0].update(kernel_seconds='1'),'stdout hash/time')

    def test_invalid_elapsed(self):
        self.reject(lambda d:d['observations'][0].update(timer='nan'),'timing/output')

    def test_wrong_exit(self):
        self.reject(lambda d:d['observations'][0].update(returncode=2),'native process')

    def test_bad_mode(self):
        self.reject(lambda d:d['cases'][0]['modes'][1]['flags'].append('--unchecked'),'flags or code digest')

    def test_wrong_published_compiler(self):
        self.reject(lambda d:d.update(compiler_sha256='a'*64),'published cleanup provenance')

    def test_wrong_source(self):
        self.reject(lambda d:d['cases'][0].update(source_sha256='a'*64),'source or oracle hash')

    def test_chunk_path(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/self.manifest.name
            x=json.loads(self.manifest.read_text())
            x['chunks'][0]['name']='../outside.json'
            p.write_text(json.dumps(x))
            with self.assertRaisesRegex(ValueError,'chunk path'):load(p)


if __name__=='__main__':unittest.main()
