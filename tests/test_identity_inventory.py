"""Test deduplication and the minimum evidence gate for the test inventory."""
import unittest
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from test_inventory import Inventory, passing_groups, sha, token_id


class Identity(unittest.TestCase):
    def test_comments_and_formatting_deduplicate(self):
        self.assertEqual(token_id('fn main()->i64{ return 1; }'),token_id('// header\nfn main( ) -> i64 {\nreturn 1; // note\n}'))

    def test_distinct_inputs_stay_distinct(self):
        self.assertNotEqual(token_id('return 1;'),token_id('return 2;'))
        self.assertNotEqual(token_id('return a b;'),token_id('return ab;'))
        self.assertNotEqual(token_id('1 .. 5'),token_id('1.5'))
        self.assertNotEqual(token_id('1e-5'),token_id('1e -5'))
        self.assertNotEqual(token_id('a @ b'),token_id('a b'))
        self.assertNotEqual(token_id('a\u00a0b'),token_id('a b'))
        self.assertNotEqual(token_id('1e+'),token_id('1 e +'))

    def test_modes_and_evidence_aliases_not_new_cases(self):
        inv=Inventory()
        inv.axiom('golden','return 1;', 'fixture')
        inv.axiom('scalar','return 1; // O3', 'archive-O3','1')
        inv.axiom('scalar','return 1; // O0', 'archive-O0','1')
        inv.axiom('scalar','return 1; // O0', 'archive-O0','1')
        self.assertEqual(inv.result()['unique_test_identities'],1)
        self.assertEqual(len(inv.result()['entries'][0]['observations']),3)
        self.assertEqual(inv.result()['categories'],{'golden':1})

    def test_unit_identity_separate_and_duplicate_rejected(self):
        inv=Inventory();inv.add('unit','Suite.Test','test.cpp',sha(b'source'))
        with self.assertRaisesRegex(ValueError,'duplicate unit'):
            inv.add('unit','Suite.Test','other.cpp',sha(b'other'))
        inv.axiom('golden','Suite.Test','fixture')
        self.assertEqual(inv.result()['unique_test_identities'],2)

    def test_order_independent_output(self):
        left,right=Inventory(),Inventory()
        for source in ('return 1;','return 2;'):left.axiom('golden',source,source)
        for source in ('return 2;','return 1;'):right.axiom('golden',source,source)
        left.axiom('scalar','return 1;','archive');right.axiom('scalar','return 1;','archive')
        self.assertEqual(left.result(),right.result())
        left,right=Inventory(),Inventory()
        left.axiom('scalar','return 1;','archive');left.axiom('golden','return 1;','fixture')
        right.axiom('golden','return 1;','fixture');right.axiom('scalar','return 1;','archive')
        self.assertEqual(left.result(),right.result())


class PassingEvidence(unittest.TestCase):
    def test_complete(self):
        log=' 1/2 Test #1: Suite.Case ........ Passed 0.1 sec\n 2/2 Test #2: golden .... Passed 0.2 sec\n100% tests passed, 0 tests failed out of 2\n'
        self.assertEqual(passing_groups(log,2),['Suite.Case','golden'])
        for bad in (log.replace('Passed 0.2','Failed 0.2'),log.replace('golden','Suite.Case'),log.replace('100%','50%')):
            with self.subTest(log=bad),self.assertRaises(ValueError):passing_groups(bad,2)


if __name__=='__main__':unittest.main()
