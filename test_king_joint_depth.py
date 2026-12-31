import unittest
from king_joint_depth import side_features, supported, choose_fixed, replay_joint
from datetime import datetime,timedelta,timezone

class JointDepthTests(unittest.TestCase):
    def test_side_features_use_only_prequote_inputs(self):
        a=side_features([.2,.1,.3,.04],[.1,.2,.3,.4],.001,.0001,1.,2.,'yes',.4)
        b=side_features([.2,.1,.3,.04],[.1,.2,.3,.4],.001,.0001,1.,2.,'no',.4)
        for x,y in zip(a['x'][:5],b['x'][:5]):self.assertAlmostEqual(x,-y)
        self.assertEqual(a['x'][5:8],b['x'][5:8])
        self.assertEqual(a['x'][8:],[-x for x in b['x'][8:]])
    def test_support_label_quantity_and_side(self):
        ev={'post':{'yes':[['.41','9'],['.43','10']],'no':[['.4','100']]}}
        self.assertFalse(supported(ev,'yes',.42))
        ev['post']['yes'][0][1]='10'
        self.assertTrue(supported(ev,'yes',.42))
    def test_joint_and_conditional_margins(self):
        self.assertIsNone(choose_fixed([dict(side='yes',p=.8,s=.1,cost=.5,price=.48)],2000.))
        self.assertIsNone(choose_fixed([dict(side='yes',p=.54,s=.95,cost=.5,price=.48)],2000.))
        a=choose_fixed([dict(side='yes',p=.8,s=.5,cost=.5,price=.48)],2000.)
        self.assertEqual(a['qty'],10)
        self.assertGreater(a['edge'],.05)
    def test_replay_unsupported_not_profit(self):
        t=datetime(2026,8,1,tzinfo=timezone.utc)
        rows=[dict(close=t.timestamp(),receipt=(t+timedelta(minutes=1)).timestamp(),at=t.timestamp()-480,
                   options=[dict(side='yes',p=.8,s=.8,cost=.5,price=.48,supported=False,won=1)])]
        a=replay_joint(rows);self.assertEqual(a['intents'],1);self.assertEqual(a['supported'],0)
        self.assertEqual(a['pnl'],0.)
