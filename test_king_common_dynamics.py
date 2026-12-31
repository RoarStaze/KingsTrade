import unittest,math
from king_common_dynamics import expanded
from king_pooled_joint import stamp
from test_king_pooled_joint import sample

class DynamicsTests(unittest.TestCase):
    def test_side_signed_and_unsigned_features(self):
        a=sample();f=a['row']['full'];f[1]=.02;f[2]=.1;f[3]=.05;f[9]=2.;f[11]=.03;f[16]=.0002;f[17]=.0001
        f[21]=.001;f[23]=.003;f[24]=.003;f[25]=.3;f[26]=.2;f[27]=.1
        a['row']['market']=f[:5]
        a['evidence']['last']['no']='.40';a['evidence']['post']['no']=[['.4','10']]
        x=expanded(a,a['evidence'],stamp('2026-07-01'),stamp('2026-08-01'))
        yes,no=x['options'];self.assertEqual(len(yes['x']),21)
        self.assertEqual(yes['x'][8],-no['x'][8])
        self.assertEqual(yes['x'][9:15],no['x'][9:15])
        self.assertEqual(yes['x'][15:],[-v for v in no['x'][15:]])
        self.assertAlmostEqual(yes['x'][14],1.0)
        self.assertAlmostEqual(yes['x'][15],.001/(.0001*math.sqrt(30)))
    def test_invalid_flow_or_variance_fail_closed(self):
        a=sample();a['row']['full'][25]=1.01
        with self.assertRaises(ValueError):expanded(a,a['evidence'],stamp('2026-07-01'),stamp('2026-08-01'))
        a['row']['full'][25]=0.;a['row']['full'][16]=-.5
        with self.assertRaises(ValueError):expanded(a,a['evidence'],stamp('2026-07-01'),stamp('2026-08-01'))
