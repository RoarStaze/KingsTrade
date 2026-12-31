import unittest,math
from king_eth_single_anchor import eth_values
class ETHSingleAnchorTest(unittest.TestCase):
    def test_quote_difference_identity(self):
        p=.6;s=.55;q=.5;v=[math.log(q/(1-q)),.02,.1,.1,1.,q-s,q-p]
        z=eth_values(v,p,s);self.assertAlmostEqual(z['eth_diff'],-.1);self.assertEqual(z['eth_logit'],0.)
        v[6]=.2
        with self.assertRaises(ValueError):eth_values(v,p,s)
