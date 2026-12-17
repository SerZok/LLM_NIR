import unittest
from unittest.mock import Mock

from formula import calculate
from oracle import InvalidOracle, Oracle, PAIRS


class FormulaTests(unittest.TestCase):
    def test_rounding(self):
        rows = calculate('a // b if b != 0 else 0', PAIRS)
        self.assertIn([-100,3,-34],rows)
        self.assertIn([1,0,0],rows)
        self.assertEqual(len(set(PAIRS)),24)

    def test_bits(self):
        self.assertEqual(calculate('bit_count((a ^ b) & 255)',[(-1,0)]),[[-1,0,8]])

    def test_reject(self):
        for expression in ['open("x")','a.real','10**1000','a >> 3','[a,b]','2**2**2']:
            with self.subTest(expression=expression):
                with self.assertRaises((ValueError, KeyError)):
                    calculate(expression,[(1,2)])

    def test_retry(self):
        llm = Oracle('model','sum',None)
        llm.ask = Mock(side_effect=[{'expression':'a//b'},{'expression':'a+b'}])
        self.assertEqual(llm.tests(),[[a,b,a+b] for a,b in PAIRS])
        self.assertEqual(llm.ask.call_count,2)

    def test_block(self):
        llm = Oracle('model','task',None)
        llm.ask = Mock(return_value={'expression':'a / b'})
        with self.assertRaises(InvalidOracle):
            llm.tests()
        self.assertEqual(llm.ask.call_count,2)
