import unittest
from king_direct_payoff import payoff, bound, select, replay

class DirectPayoffTests(unittest.TestCase):
    def option(self, **kw):
        return dict(dict(side='yes',p=.8,cost=.5,direct=.10,supported=True,won=1),**kw)
    def test_label_is_net_only_on_support(self):
        self.assertEqual(payoff(self.option(supported=False)),0.)
        self.assertEqual(payoff(self.option(won=1)),.5)
        self.assertEqual(payoff(self.option(won=0)),-.5)
    def test_economic_bounds(self):
        self.assertAlmostEqual(bound(9,.8),.2)
        self.assertEqual(bound(-9,.8),-.8)
        with self.assertRaises(ValueError):bound(float('nan'),.5)
    def test_both_gates_and_risk(self):
        self.assertIsNone(select([self.option(direct=.049)],2000.))
        self.assertIsNone(select([self.option(p=.54)],2000.))
        self.assertIsNone(select([self.option()],10.))
        self.assertEqual(select([self.option(),self.option(side='no',direct=.2)],2000.)['side'],'no')
    def test_replay_unsupported_is_zero_and_hold_to_receipt(self):
        rows=[dict(at=100,close=580,receipt=600,options=[self.option(supported=False)]),
              dict(at=200,close=680,receipt=700,options=[self.option(won=0)]),
              dict(at=699,close=1179,receipt=1200,options=[self.option()])]
        r=replay(rows);self.assertEqual(r['intents'],2);self.assertEqual(r['supported'],1)
        self.assertEqual(r['pnl'],-5.);self.assertEqual(r['drawdown'],5.)
