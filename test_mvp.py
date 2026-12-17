import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import oracle
import tester


class Tests(unittest.TestCase):
    def test_reference(self):
        llm = oracle.Oracle('model','task',None)
        llm.ask = lambda *args: dict(cases=[[1,2,99],[2,1,1],[0,0,9]])
        self.assertEqual(llm.tests(max,'direct'),[[1,2,2],[2,1,2],[0,0,0]])

    def test_empty(self):
        llm = oracle.Oracle('model','task',None)
        llm.ask = lambda *args: dict(cases=[])
        with self.assertRaises(ValueError):
            llm.tests()

    @patch('oracle.Oracle.tests',return_value=[[1,2,3]])
    @patch('oracle.Oracle.code',return_value='new')
    @patch('sandbox.check')
    def test_gate(self,check,code,tests):
        args = SimpleNamespace(model='model',fixes=1)
        for end in ('passed','failed'):
            def simulate(folder,cases,broken):
                (folder/'tests.cpp').write_text('test', encoding='utf8')
                return dict(status='failed' if folder.name=='0' else end,seconds=1,detail='x')
            check.side_effect = simulate
            with tempfile.TemporaryDirectory() as tmp:
                row = tester.run(Path(tmp),args,'sample','sum','defect','old')
                self.assertEqual((Path(tmp)/'sample/approved.cpp').exists(),end=='passed')
                self.assertEqual(tester.summary([row])['detection_pct'],100)
                self.assertEqual(row['iterations'],2)
                self.assertEqual(check.call_args_list[-1].args[1],check.call_args_list[-2].args[1])
