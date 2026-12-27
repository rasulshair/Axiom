"""Reject altered mutation counts, separate seed results and corpus replay evidence."""
import gzip
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from range_fuzz_evidence import validate


class RangeFuzzEvidence(unittest.TestCase):
    def setUp(self):
        p=ROOT/'metrics/verification'
        self.record=json.loads((p/'range-fuzz-replay.json').read_text())
        name=self.record['campaign']
        self.campaign=json.loads((ROOT/'metrics'/f'fuzz-{name}.json').read_text())
        self.raw=gzip.decompress((ROOT/'metrics'/f'fuzz-{name}.log.gz').read_bytes())
        self.original=(p/'range-fuzz-original.log').read_bytes()
        self.augmented=(p/'range-fuzz-augmented.log').read_bytes()
        self.archive=(p/'range-fuzz-corpus.tar.gz').read_bytes()
        self.replay=gzip.decompress((p/'range-fuzz-replay.log.gz').read_bytes())

    def check(self):
        return validate(self.campaign,self.record,self.raw,self.original,self.augmented,self.archive,self.replay)

    def test_complete(self):
        self.assertEqual(self.check(),((670,1764),(679,1974),1214,1215))

    def test_inflated_count(self):
        self.campaign['executions']+=1215
        with self.assertRaisesRegex(ValueError,'campaign outcome'):
            self.check()

    def test_seed_replay_counted(self):
        self.record['included_in_campaign_totals']=True
        with self.assertRaisesRegex(ValueError,'replay provenance'):
            self.check()

    def test_changed_seed(self):
        key=next(k for k in self.record['preflight']['seeds'] if '/range-' in k)
        self.record['preflight']['seeds'][key]['source']+=' '
        with self.assertRaisesRegex(ValueError,'seed digest'):
            self.check()

    def test_swapped_seed_logs(self):
        self.original,self.augmented=self.augmented,self.original
        with self.assertRaisesRegex(ValueError,'seed initialization'):
            self.check()

    def test_changed_archive(self):
        self.archive += b'wrong'
        with self.assertRaisesRegex(ValueError,'replay provenance'):
            self.check()

    def test_missing_replay(self):
        self.replay=b''
        with self.assertRaisesRegex(ValueError,'replay provenance'):
            self.check()


if __name__=='__main__':
    unittest.main()
