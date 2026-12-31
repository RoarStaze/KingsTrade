import unittest
from king_source_flow_anchor import flow_values
class SourceFlowAnchorTest(unittest.TestCase):
    def test_one_predeclared_flow_field(self):
        a=[100,50,-20,-1,1,.6];b=[-100,-5,10,1,-1,-.2]
        self.assertAlmostEqual(flow_values(a,b)['mean_flow'],.2)
        self.assertEqual(flow_values(a,b)['lighter'],.6)
        a[0]=-1000
        self.assertAlmostEqual(flow_values(a,b)['mean_flow'],.2)
        a[5]=1.5
        with self.assertRaises(ValueError):flow_values(a,b)
