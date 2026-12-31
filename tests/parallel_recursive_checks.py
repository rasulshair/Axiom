"""Require recursive source, oracle, callback order and frame-lifecycle evidence."""
import copy
import gzip
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from parallel_recursive_evidence import validate, digest
from parallel_recursive_race_evidence import validate as validate_race


def record(name):
    return json.loads(gzip.decompress((ROOT/'metrics/verification'/name).read_bytes()))


class ParallelRecursiveEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.native=record('parallel-recursive.json.gz')
        cls.race=record('parallel-recursive-race.json.gz')

    def test_complete_records(self):
        self.assertEqual(validate(self.native),(6,48,8,10))
        self.assertEqual(validate_race(self.race),(8,16))

    def test_missing_level(self):
        data=copy.deepcopy(self.native)
        data['rows'].pop()
        with self.assertRaisesRegex(ValueError,'observation inventory'):
            validate(data)

    def test_reused_frame_corrupts_numeric_answer(self):
        data=copy.deepcopy(self.native)
        row=next(r for r in data['rows'] if r['kind']=='heap' and r['mode']=='parallel-all')
        row['result'][1]='0\n'+row['result'][1]
        with self.assertRaisesRegex(ValueError,'native oracle'):
            validate(data)

    def test_changed_trap_order(self):
        data=copy.deepcopy(self.native)
        row=next(r for r in data['rows'] if r['kind']=='trap')
        row['result'][1]=row['result'][1].replace('99\n','')
        with self.assertRaisesRegex(ValueError,'native oracle'):
            validate(data)

    def test_alias_callback_reintroduced(self):
        data=copy.deepcopy(self.native)
        row=next(r for r in data['rows'] if r['kind']=='alias' and r['mode']=='parallel-all')
        row['raw_ir']=next(r['raw_ir'] for r in data['rows'] if r['kind']=='tail' and r['mode']=='parallel-all')
        row['ir_sha256']=digest(row['raw_ir'])
        with self.assertRaisesRegex(ValueError,'callback legality'):
            validate(data)

    def test_recursive_order_not_just_callback_count(self):
        data=copy.deepcopy(self.race)
        obs=data['rows'][0]['runs'][0]
        obs['stderr']=obs['stderr'].replace('trace=AAABBB','trace=ABABAB')
        with self.assertRaisesRegex(ValueError,'order/lifecycle'):
            validate_race(data)

    def test_recursive_fallback_cannot_use_nonnull_team(self):
        data=copy.deepcopy(self.race)
        obs=data['rows'][0]['runs'][1]
        obs['stderr']=obs['stderr'].replace('null_runs=6','null_runs=0')
        with self.assertRaisesRegex(ValueError,'order/lifecycle'):
            validate_race(data)

    def test_recursive_instrumentation_must_cover_writes(self):
        data=copy.deepcopy(self.race)
        row=data['rows'][0]
        row['instrumented_ir']=row['instrumented_ir'].replace('call void @__tsan_write','call void @untracked_write')
        row['instrumented_ir_sha256']=digest(row['instrumented_ir'])
        with self.assertRaisesRegex(ValueError,'memory access not instrumented'):
            validate_race(data)

    def test_recursive_runtime_provenance(self):
        data=copy.deepcopy(self.race)
        data['runtime_sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'runtime identity'):
            validate_race(data)

    def test_live_source_inventory(self):
        with self.assertRaisesRegex(ValueError,'live recursion inventory'):
            validate(self.native,detail='')


if __name__=='__main__':
    unittest.main()
