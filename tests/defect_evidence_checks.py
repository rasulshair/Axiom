"""Count each documented fixed defect once even with linked test references."""
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from defect_evidence import inventory


class DefectEvidence(unittest.TestCase):
    def test_actual_register(self):
        data=inventory(ROOT)
        # The current BUG-019 uses a leading Markdown link, unlike earlier entries.
        log=(ROOT/'docs/BUGS.md').read_text()
        incident=log.split('### BUG-019',1)[1].split('\n### BUG-',1)[0]
        (self.root/'docs/BUGS.md').write_text('### BUG-019'+incident)
        (self.root/'tests/launcher_path.py').write_bytes((ROOT/'tests/launcher_path.py').read_bytes())
        self.assertEqual(inventory(self.root)['fixes_with_test'],1)
        self.assertGreaterEqual(data['entries'],19)

    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        (self.root/'docs').mkdir(); (self.root/'tests').mkdir()
        (self.root/'tests/case.py').write_text('pass\n')
        (self.root/'outside.py').write_text('pass\n')

    def write(self,*bodies):
        text='# Confirmed bugs\n'
        for i,body in enumerate(bodies,1):
            text+=f'\n### BUG-{i:03d} — regression\n- Found by: test\n- Phase: driver\n- Severity: usability\n'+body+'\n'
        (self.root/'docs/BUGS.md').write_text(text)

    def test_raw_and_linked(self):
        self.write('- Fix: fixed\n- Regression test: tests/case.py',
                   '- Fix: fixed\n- Regression test: [case](../tests/case.py#L1), documented')
        self.assertEqual(inventory(self.root)['fixes_with_test'],2)

    def test_multiple_regression_fields_count_once(self):
        self.write('- Fix: fixed\n- Regression test: tests/case.py\n- Regression test: [case](../tests/case.py)')
        self.assertEqual(inventory(self.root)['fixes_with_test'],1)

    def test_missing_or_unfixed(self):
        self.write('- Fix: fixed\n- Regression test: tests/absent.py',
                   '- Regression test: tests/case.py')
        self.assertEqual(inventory(self.root)['fixes_with_test'],0)

    def test_references_outside_test_scope(self):
        self.write('- Fix: fixed\n- Regression test: [outside](../outside.py)',
                   '- Fix: fixed\n- Regression test: tests/../outside.py')
        self.assertEqual(inventory(self.root)['fixes_with_test'],0)

    def test_duplicate_bug_id(self):
        self.write('- Fix: fixed','- Fix: fixed')
        path=self.root/'docs/BUGS.md'
        path.write_text(path.read_text().replace('BUG-002','BUG-001'))
        with self.assertRaisesRegex(ValueError,'duplicate'):
            inventory(self.root)

    def test_missing_metadata(self):
        self.write('- Fix: fixed')
        path=self.root/'docs/BUGS.md'
        path.write_text(path.read_text().replace('- Phase: driver\n',''))
        with self.assertRaisesRegex(ValueError,'Phase'):
            inventory(self.root)


if __name__=='__main__':
    unittest.main()
