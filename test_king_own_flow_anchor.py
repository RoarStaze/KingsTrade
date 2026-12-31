import unittest
from king_own_flow_anchor import values
class OwnFlowTest(unittest.TestCase):
    def test_validated_predeclared_fields(self):
        a=[0.]*24;a[1]=.4;a[17]=-.7;a[2]=99
        self.assertEqual(values(a),dict(flow15=.4,flow60=-.7))
        a[17]=1.1
        with self.assertRaises(ValueError):values(a)
