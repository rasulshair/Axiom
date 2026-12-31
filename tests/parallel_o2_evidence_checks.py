"""Retained O2 native/race records must reject mutated or incomplete observations."""
import copy
import gzip
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from parallel_o2_composed_evidence import validate
from parallel_o2_race_evidence import validate as validate_race
from parallel_o2_composed import digest


def record(name):
    return json.loads(gzip.decompress((ROOT/'metrics/verification'/name).read_bytes()))


class ParallelO2Evidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.native=record('parallel-o2-composed.json.gz')
        cls.race=record('parallel-o2-race.json.gz')

    def test_complete_native_and_race(self):
        self.assertEqual(validate(self.native),(79,316,32,36))
        self.assertEqual(validate_race(self.race),(34,68))

    def test_missing_reference(self):
        data=copy.deepcopy(self.native)
        data['rows'].pop(0)
        with self.assertRaisesRegex(ValueError,'observation inventory'):
            validate(data)

    def test_o3_route_is_not_o2(self):
        data=copy.deepcopy(self.native)
        data['rows'][3]['flags'][0]='-O3'
        with self.assertRaisesRegex(ValueError,'route fingerprint'):
            validate(data)

    def test_trap_diagnostic_change(self):
        data=copy.deepcopy(self.native)
        row=next(row for row in data['rows'] if row['result'][0]==2)
        row['result'][2]=''
        with self.assertRaisesRegex(ValueError,'native oracle'):
            validate(data)

    def test_nonparallel_ir_substitution(self):
        data=copy.deepcopy(self.native)
        row=data['rows'][3]
        row['raw_ir']=data['rows'][1]['raw_ir']
        row['ir_sha256']=digest(row['raw_ir'])
        with self.assertRaisesRegex(ValueError,'unexpected dispatch'):
            validate(data)

    def test_fallback_inventory(self):
        data=copy.deepcopy(self.race)
        data['cases'][0]['runs'].pop()
        with self.assertRaisesRegex(ValueError,'race mode inventory'):
            validate_race(data)

    def test_fault_injection_not_observed(self):
        data=copy.deepcopy(self.race)
        data['cases'][0]['runs'][1]['stderr']=data['cases'][0]['runs'][0]['stderr']
        with self.assertRaisesRegex(ValueError,'race worker lifecycle'):
            validate_race(data)

    def test_multi_dispatch_team_not_stable(self):
        data=copy.deepcopy(self.race)
        row=next(row for row in data['cases'] if row['multi'])
        row['runs'][0]['stderr']=row['runs'][0]['stderr'].replace('stable_team=1','stable_team=0')
        with self.assertRaisesRegex(ValueError,'race worker lifecycle'):
            validate_race(data)

    def test_callback_access_not_instrumented(self):
        data=copy.deepcopy(self.race)
        row=next(row for row in data['cases'] if row['multi'])
        row['instrumented_ir']=row['instrumented_ir'].replace('call void @__tsan_write','call void @untracked_write')
        row['instrumented_ir_sha256']=digest(row['instrumented_ir'])
        with self.assertRaisesRegex(ValueError,'callback memory access'):
            validate_race(data)

    def test_detached_runtime_fingerprint(self):
        data=copy.deepcopy(self.race)
        data['runtime_sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'parallel runtime identity'):
            validate_race(data)

    def test_wrong_source_provenance(self):
        data=copy.deepcopy(self.native)
        data['source_hashes']['tests/parallel_generated.py']='0'*64
        with self.assertRaisesRegex(ValueError,'compiler/source provenance'):
            validate(data)

    def test_missing_live_case(self):
        with self.assertRaisesRegex(ValueError,'live O2 result inventory'):
            validate(self.native,detail='')


if __name__ == '__main__':
    unittest.main()
