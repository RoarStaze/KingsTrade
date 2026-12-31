import unittest
from king_dollar_ranking_audit import picks,ledger
from king_debit_cap import choose,replay

class DollarRankingAuditTest(unittest.TestCase):
    def test_rank_with_unchanged_eligibility(self):
        a=dict(side='yes',p=.45,s=.8,cost=.25,qty=.4,debit=.1,price=.24,supported=True,won=0)
        b=dict(side='no',p=.9,s=.8,cost=.79,qty=.12,debit=.0948,price=.77,supported=True,won=1)
        # Per-unit and dollar both choose first initially.
        self.assertEqual(picks([a,b],2000.)[1]['side'],'yes')
        a=dict(a,p=.35,s=.8)
        b=dict(b,p=.99,s=.8)
        self.assertEqual(choose([a,b],2000.)['side'],'no')
        self.assertEqual(picks([a,b],2000.)[1]['side'],'yes')
        # Removing support in the forecast gate does not create a new candidate.
        self.assertEqual(picks([dict(a,s=.01),b],2000.)[1]['side'],'no')
    def test_ledger_exact_control_and_hold(self):
        a=dict(side='yes',p=.65,s=.8,cost=.45,qty=.2,debit=.09,price=.44,supported=True,won=1)
        rows=[dict(close=900,at=600,receipt=1000,options=[a]),dict(close=1100,at=800,receipt=1200,options=[a]),dict(close=1800,at=1500,receipt=1900,options=[a])]
        self.assertEqual(ledger(rows,False)['replay'],replay(rows))
        self.assertEqual(ledger(rows,True)['replay'],replay(rows))
        self.assertEqual(ledger(rows,True)['dual_eligible'],0)
