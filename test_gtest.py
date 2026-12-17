import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from sandbox import google_tests, google_result


class GoogleTests(unittest.TestCase):
    def test_driver(self):
        text = google_tests([(-100,3,-34),(0,0,0)])
        self.assertIn('EXPECT_EQ(-34, solve(-100, 3))',text)
        self.assertEqual(text.count('TEST(Solve,'),2)
        for cases in ([], [('bad',1,2)],[(0,1,2**31)]):
            with self.assertRaises(ValueError):
                google_tests(cases)

    def test_xml(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = 'log\nNIR_GTEST_XML\n<testsuites><testsuite><testcase name="Case00" result="completed"><failure/></testcase></testsuite></testsuites>'
            cases = [(1,2,3)]
            result = google_result(root,cases,data,14)
            self.assertEqual(result['failed_cases'],['Case00'])
            self.assertEqual(result['status'],'failed')
            self.assertTrue((root/'report.xml').exists())
            self.assertEqual(google_result(root,cases,data,0)['status'],'runtime_error')
            self.assertEqual(google_result(root,cases*2,data,14)['status'],'runtime_error')
            self.assertEqual(google_result(root,cases,'',0)['status'],'runtime_error')
