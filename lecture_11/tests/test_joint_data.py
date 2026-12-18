import math
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'src'))
from joint_data import rows, validate_target, HOME

class JointDataTest(unittest.TestCase):
    def test_reordered_and_missing_fields(self):
        result=rows(SimpleNamespace(name=['panda_joint2','panda_joint1'],position=[.2,.1],velocity=[],effort=[]))
        self.assertEqual(result['panda_joint1']['position'],.1)
        self.assertIsNone(result['panda_joint1']['effort'])
    def test_malformed_array(self):
        with self.assertRaises(ValueError): rows(SimpleNamespace(name=['a','b'],position=[1],velocity=[],effort=[]))
    def test_ambiguous_duplicate(self):
        with self.assertRaises(ValueError): rows(SimpleNamespace(name=['a','a'],position=[1,2],velocity=[],effort=[]))
    def test_nonfinite_and_out_of_limits(self):
        for bad in ([math.nan]+HOME[1:],[9]+HOME[1:],HOME[:3]):
            with self.assertRaises(ValueError): validate_target(bad)
        self.assertEqual(validate_target(HOME),HOME)
if __name__=='__main__': unittest.main()
