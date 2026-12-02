import unittest
from ledger import restore
D='abc'
def decision(t, trade=None):
    return dict(event='decision',ticker=t,close=20,time=12,p=.7,mid=.6,trade=trade,model_sha256=D)
T=dict(side='yes',quantity=2,cost=.9,fee=.04)
def settlement(t, result, pnl):
    return dict(event='settlement',ticker=t,time=21,result=result,pnl=pnl,balance=2000+pnl)
class LedgerTests(unittest.TestCase):
    def test_resume_pending(self):
        s=restore([decision('a',T)],D)
        self.assertEqual(s['balance'],2000)
        self.assertEqual(s['pending']['a']['trade'],T)
    def test_resume_settled(self):
        s=restore([decision('a',T),settlement('a','yes',1.1),decision('b')],D)
        self.assertAlmostEqual(s['balance'],2001.1)
        self.assertEqual(s['trades'],1)
        self.assertEqual(s['wins'],1)
        self.assertEqual(s['seen'],{'a','b'})
        self.assertEqual(s['fees'],.04)
    def test_duplicates(self):
        with self.assertRaises(ValueError): restore([decision('a'),decision('a')],D)
    def test_duplicate_settlement(self):
        with self.assertRaises(ValueError): restore([decision('a',T),settlement('a','yes',1.1),settlement('a','yes',1.1)],D)
    def test_wrong_model(self):
        with self.assertRaises(ValueError): restore([decision('a')],'other')
    def test_wrong_pnl(self):
        with self.assertRaises(ValueError): restore([decision('a',T),settlement('a','yes',9)],D)
    def test_open_position(self):
        with self.assertRaises(ValueError): restore([decision('a',T),decision('b',T)],D)
