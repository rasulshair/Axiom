"""Review validator against real captured archive and deliberate corruptions.
Mutation fixtures are not measurements and are never stored in the archive.
"""
from pathlib import Path
import copy
import gzip
import importlib.util
import json
import unittest

ROOT=Path(__file__).resolve().parents[1]
METRICS=ROOT/'metrics/verification'
spec=importlib.util.spec_from_file_location('validator',ROOT/'scripts/stencil_profitability_evidence.py')
v=importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)
SHAPE=(METRICS/'stencil-profitability-shape.json').read_bytes()
RAW=json.loads(gzip.decompress((METRICS/'stencil-profitability-timing.json.gz').read_bytes()))

def change(path,value,obj):
    for key in path[:-1]:
        obj=obj[key]
    obj[path[-1]]=value

class Replay(unittest.TestCase):
    def test_actual(self):
        self.assertEqual(len(v.verify(SHAPE,RAW)),3)

    def test_bad_archive(self):
        cases=[
            (['shape_sha256'],'wrong'),
            (['compiler_sha256'],'wrong'),
            (['base_revision'],'unverified'),
            (['utc'],'not-a-timestamp'),
            (['host','llvm'],'17.0.0'),
            (['host','cpu'],''),
            (['host','threads','OMP_NUM_THREADS'],'2'),
            (['host','core'],-1),
            (['cases',0,'modes',0,'binary_sha256'],'wrong'),
            (['cases',0,'modes',1,'flags'],['-O3']),
            (['observations'],RAW['observations'][:-1]),
            (['observations'],list(reversed(RAW['observations']))),
            (['observations',2,'returncode'],1),
            (['observations',3,'stderr'],'failure'),
            (['observations',4,'stdout'],'0\nwrong\n'),
            (['observations',5,'initialization_plus_sweeps_seconds'],-1),
            (['observations',6,'wall_ns'],0),
        ]
        for path,value in cases:
            with self.subTest(path=path):
                data=copy.deepcopy(RAW)
                change(path,value,data)
                with self.assertRaises(ValueError):
                    v.verify(SHAPE,data)

    def test_timer_exceeds_process(self):
        data=copy.deepcopy(RAW)
        row=data['observations'][0]
        row['stdout']='10\n'+row['stdout'].split('\n',1)[1]
        row['initialization_plus_sweeps_seconds']=10
        with self.assertRaisesRegex(ValueError,'timer exceeds process'):
            v.verify(SHAPE,data)

    def test_pair_deltas(self):
        results=v.verify(SHAPE,RAW)
        for result in results:
            delta=result['paired_delta']
            self.assertLessEqual(delta['min_s'],delta['median_s'])
            self.assertLessEqual(delta['median_s'],delta['max_s'])
            self.assertEqual(delta['count'],10)

    def test_bad_shape(self):
        cases=[
            (['rows',0,'source'],'wrong'),
            (['rows',1,'expected_sha256'],'wrong'),
            (['rows',2,'graph_removed'],1),
            (['rows',0,'llvm',1,'stores'],0),
            (['rows',0,'llvm',1,'text'],'wrong'),
            (['rows',2,'native',2,'binary_sha256'],'wrong'),
        ]
        for path,value in cases:
            with self.subTest(path=path):
                data=json.loads(SHAPE)
                change(path,value,data)
                with self.assertRaises(ValueError):
                    v.verify_plan(data)

    def test_raw_graph_replay(self):
        spec=importlib.util.spec_from_file_location('proof',ROOT/'bench/stencil_profitability_proof.py')
        proof=importlib.util.module_from_spec(spec)
        spec.loader.exec_module(proof)
        raw=json.loads(gzip.decompress((METRICS/'stencil-profitability-proof.json.gz').read_bytes()))
        self.assertEqual(proof.validate(SHAPE,raw),3)
        for what, mutate in [
            ('altered graph', lambda r:r['rows'][0].update(after='wrong')),
            ('missing index with recomputed hash', lambda r:r['rows'][1].update(
                after=r['rows'][1]['after'].replace('check_index dim=0','unchecked_index dim=0',1))),
            ('missing reference', lambda r:r['rows'][2]['references'].pop()),
            ('wrong output',lambda r:r['rows'][0]['references'][0].update(body='0\n')),
        ]:
            with self.subTest(what=what):
                changed=copy.deepcopy(raw)
                mutate(changed)
                # Recompute the graph hash to test actual proof checks rather than a stale digest.
                for row in changed['rows']:
                    row['after_sha256']=proof.sha(row['after'].encode())
                with self.assertRaises(ValueError):
                    proof.validate(SHAPE,changed)

if __name__=='__main__':
    unittest.main(verbosity=2)
