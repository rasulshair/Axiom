"""Validate the paired container control and reject invalid section sizes."""
import copy
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'bench'),str(ROOT/'scripts')]
from storage_evidence import validate, text_size


class SectionSize(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(text_size('.text                 123   4096\n.rodata 4 9000\n'),123)

    def test_absent_or_ambiguous(self):
        for output in ('', '.text -1 4096\n', '.text 0 4096\n',
                       '.text 32 4096\n.text 63 4097\n', '.text 12.5 4096\n'):
            with self.subTest(output=output), self.assertRaises(ValueError):
                text_size(output)


class StorageStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=json.loads((ROOT/'metrics/verification/storage-bench.json').read_text())

    def reject(self, mutate, reason):
        data=copy.deepcopy(self.data)
        mutate(data)
        with self.assertRaisesRegex(ValueError,reason):
            validate(data,ROOT)

    def test_complete(self):
        rows,counts=validate(self.data,ROOT)
        self.assertEqual(len(rows),15)
        self.assertEqual(set(counts),{'cpp-vector','cpp-array','direct','graph','late'})

    def test_missing_workload(self):
        self.reject(lambda d:d['cases'].pop(),'inventory')

    def test_wrong_output(self):
        self.reject(lambda d:d['cases'][0]['samples'][0].update(stdout_sha256='0'*64),'raw output')

    def test_reordered_sample(self):
        self.reject(lambda d:d['cases'][0]['samples'][0].update(position=2),'sample inventory')

    def test_wrong_container_source(self):
        self.reject(lambda d:d['sources'].update({'bench/cpp/boundary_array_saxpy.cpp':'0'*64}),'source hashes')

    def test_missing_size(self):
        self.reject(lambda d:d['cases'][0]['artifacts']['cpp-array'].update(size=''),'section size')

    def test_wrong_size_digest(self):
        self.reject(lambda d:d['cases'][0]['artifacts']['cpp-array'].update(size='.text 1 0\n'),'size digest')

    def test_wrong_codegen(self):
        self.reject(lambda d:d['cases'][4]['artifacts']['cpp-array'].update(asm='invalid'),'assembly digest')

    def test_wrong_flags(self):
        self.reject(lambda d:d['modes']['cpp-array'].append('-ffast-math'),'schedule and flags')


if __name__=='__main__':
    unittest.main()
