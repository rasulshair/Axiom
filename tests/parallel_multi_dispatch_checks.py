"""Reject incorrect generated team-lifetime observations."""
import gzip
import json
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from parallel_multi_dispatch_evidence import validate
from parallel_multi_dispatch import digest


class ParallelMultiDispatchEvidence(unittest.TestCase):
    def setUp(self):
        self.record=json.loads(gzip.decompress((ROOT/'metrics/verification/parallel-multi-dispatch.json.gz').read_bytes()))

    def row(self,kind,n,mode):
        return next(r for r in self.record['records'] if (r['kind'],r['n'],r['mode'])==(kind,n,mode))

    def reject(self,pattern):
        with self.assertRaisesRegex(ValueError,pattern):
            validate(self.record)

    def test_complete(self):
        self.assertEqual(validate(self.record),(9,36,27,8))

    def test_missing_case(self):
        self.record['records'].pop()
        self.reject('inventory')

    def test_wrong_output_even_with_digest(self):
        row=self.row('shift',33,'parallel-all')
        row['stdout']+='0\n'
        row['stdout_sha256']=digest(row['stdout'])
        self.reject('native oracle')

    def test_trap_prefix_missing(self):
        row=self.row('trap',33,'parallel-all')
        row['stdout']='99\n'
        row['stdout_sha256']=digest(row['stdout'])
        self.reject('native oracle')

    def test_trap_source_coordinate(self):
        row=self.row('trap',9,'parallel-all')
        row['stderr']=row['stderr'].replace('axiom:8:', 'axiom:1:')
        row['stderr_sha256']=digest(row['stderr'])
        self.reject('native oracle')

    def test_wrong_pass(self):
        self.row('chain',1,'parallel-all')['flags'].remove('--ir-dse')
        self.reject('route flags')

    def test_wrong_dispatch_targets(self):
        row=self.row('chain',17,'parallel-all')
        lines=row['llvm_ir'].splitlines(keepends=True)
        pos=[i for i,line in enumerate(lines) if 'call ' in line and '@ax_team_run(' in line]
        index=next(i for i in pos if '@ax.parallel.second.' in lines[i])
        lines[index]=lines[index].replace('@ax.parallel.second.', '@ax.parallel.first.')
        row['llvm_ir']=''.join(lines)
        row['ir_sha256']=digest(row['llvm_ir'])
        self.reject('static call targets')

    def test_stale_lifecycle_label(self):
        self.row('shift',33,'parallel-all')['lifecycle']['run']=2
        self.reject('lifecycle')

    def test_refused_callback(self):
        row=self.row('shift',33,'parallel-all')
        row['llvm_ir']=row['llvm_ir'].replace('@ax.parallel.first.', '@ax.parallel.shifted.')
        row['ir_sha256']=digest(row['llvm_ir'])
        self.reject('callback legality')

    def test_wrong_install_hash(self):
        self.record['compiler_sha256']='0'*64
        self.reject('provenance')

    def test_missing_release_log(self):
        with self.assertRaisesRegex(ValueError,'release'):
            validate(self.record,'')


if __name__=='__main__':
    unittest.main()
