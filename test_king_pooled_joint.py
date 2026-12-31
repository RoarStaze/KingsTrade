import unittest,math
from datetime import datetime,timezone,timedelta
from king_pooled_joint import make_row, train_eligible, stamp

def sample(close=None):
    c=close or stamp('2026-07-11')
    f=[0.]*28;f[5]=math.log(.6/.4);f[6]=.1;f[7]=.1;f[10]=.01;f[12]=1.;f[14]=.001;f[15]=.0001
    return dict(row=dict(ticker='demo',close=c.isoformat(),checkpoint=(c-timedelta(seconds=480)).isoformat(),
        receipt=(c+timedelta(seconds=1)).isoformat(),y=1,p=.6,market=[0.]*5,full=f,bid='.5',ask='.6'),
        stale=.5,sigma=.0001,evidence={'last':{'yes':'.50'},'post':{'yes':[['.5','10']],'no':[]}})

class PooledJointTests(unittest.TestCase):
    def test_compatible_schema_and_support(self):
        a=sample();r=make_row(a,a['evidence'],stamp('2026-07-01'),stamp('2026-08-01'))
        self.assertEqual(len(r['options'][0]['x']),8)
        self.assertTrue(r['options'][0]['supported'])
        a['sigma']=.01
        with self.assertRaises(ValueError):make_row(a,a['evidence'],stamp('2026-07-01'),stamp('2026-08-01'))
    def test_august_cutoff_and_receipt_embargo(self):
        c=stamp('2026-08-01')
        self.assertTrue(train_eligible(c-timedelta(hours=1),c-timedelta(seconds=1801)))
        self.assertFalse(train_eligible(c-timedelta(hours=1),c-timedelta(seconds=1800)))
        self.assertFalse(train_eligible(c,c+timedelta(seconds=1)))
    def test_protected_market_rejected(self):
        a=sample(stamp('2026-12-03'))
        with self.assertRaises(ValueError):make_row(a,a['evidence'],stamp('2026-12-01'),stamp('2026-12-04'))
