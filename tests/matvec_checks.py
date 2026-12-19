"""Check rectangular workload construction and reject altered raw evidence."""
import copy
import importlib.util
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'bench'),str(ROOT/'scripts')]
from matvec_bench import CASES, MODES, ROUNDS, expected, source, order
from matvec_evidence import validate
from boundary_bench import parse_output


class Workload(unittest.TestCase):
    def test_hand_computed_rectangular(self):
        self.assertEqual(expected(2,3,2),b'50\n-21\n')

    def test_shape_and_loop_order(self):
        row=source(2,3,2); column=source(2,3,2,True)
        self.assertIn('a:[f64;2,3]',row)
        self.assertIn('for i in 0..2 {\n        for k in 0..3',row)
        self.assertIn('for k in 0..3 {\n        for i in 0..2',column)
        self.assertIn('y[i] = y[i] + a[i,k]*x[k]',row)
        self.assertIn('y[i] = y[i] + a[i,k]*x[k]',column)

    def test_rotation_inventory(self):
        self.assertEqual(len({(r,c,w) for r,c,w in CASES}),len(CASES))
        for idx in range(len(CASES)):
            self.assertEqual(set(order(idx)),set(MODES))
            self.assertEqual(len(order(idx)),len(MODES))
        self.assertEqual(ROUNDS,10)

    def test_python_reference(self):
        spec=importlib.util.spec_from_file_location('rect_matvec',ROOT/'bench/python/rect_matvec.py')
        mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
        duration,values=mod.scalar(2,3,2)
        self.assertEqual(values,[50,-21]);self.assertGreater(duration,0)

    def test_wrong_shape_or_element_rejected(self):
        for value in (b'50\n', b'50\n-20\n',b'-21\n50\n'):
            with self.subTest(value=value),self.assertRaises(ValueError):
                parse_output(b'0.01\n'+value,expected(2,3,2))


class Archive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=json.loads((ROOT/'metrics/verification/matvec-bench.json').read_text())

    def reject(self,mutate,reason):
        data=copy.deepcopy(self.data);mutate(data)
        with self.assertRaisesRegex(ValueError,reason):validate(data,ROOT)

    def test_complete(self):
        rows=validate(self.data,ROOT)
        self.assertEqual(len(rows),len(CASES))
        self.assertEqual(set(rows[0]['times']),set(MODES))

    def test_missing_shape(self):
        self.reject(lambda d:d['cases'].pop(),'case inventory')

    def test_swapped_shape(self):
        self.reject(lambda d:d['cases'][0].update(rows=7,cols=3),'case inventory')

    def test_changed_ordered_source(self):
        self.reject(lambda d:d['cases'][0].update(column_sha256='0'*64),'source and oracle')

    def test_changed_expected_output(self):
        self.reject(lambda d:d['cases'][0].update(expected_sha256='0'*64),'source and oracle')

    def test_changed_output(self):
        self.reject(lambda d:d['cases'][0]['mode_runs'][0]['samples'][1].update(stdout_sha256='0'*64),'raw output')

    def test_changed_flags(self):
        self.reject(lambda d:d['modes']['cpp-column'].append('-ffast-math'),'flags and schedule')

    def test_changed_source_implementation(self):
        self.reject(lambda d:d['sources'].update({'bench/cpp/rect_matvec.cpp':'0'*64}),'workload hashes')

    def test_changed_accepted_binary(self):
        self.reject(lambda d:d['cases'][0]['reference'].update(binary_sha256='0'*64),'accepted binary')

    def test_missing_round(self):
        self.reject(lambda d:d['cases'][0]['mode_runs'][0]['samples'].pop(),'sample inventory')

    def test_changed_wall(self):
        self.reject(lambda d:d['cases'][0]['mode_runs'][0]['samples'][1].update(wall_ns=1),'Hyperfine process time')

    def test_missing_host(self):
        self.reject(lambda d:d['host'].pop('visible_mem_kib'),'complete host metadata')

    def test_changed_capture(self):
        self.reject(lambda d:d.update(capture_sha256='0'*64),'capture wrapper')

    def test_changed_hyperfine_statistics(self):
        self.reject(lambda d:d['cases'][0]['mode_runs'][0]['hyperfine'].update(median=0),'Hyperfine statistics')

    def test_changed_warmup(self):
        self.reject(lambda d:d['cases'][0]['mode_runs'][0]['samples'][0].update(stdout_sha256='0'*64),'warmup output')


if __name__=='__main__':
    unittest.main()
