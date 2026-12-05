import unittest
from king_execution_evidence import entry_prices, print_evidence, route_report, audit_event

class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.e=dict(ticker='K',observed=100,side='yes',ask=.42,market=.40,probability=.60,won=1)
        self.q=dict(yes=dict(low=.36,high=.45),no=dict(low=.55,high=.64))
    def test_passive_limit(self):
        self.assertEqual(entry_prices(self.e),(.42,.38))
    def test_oriented_prints_and_strict_time(self):
        trades=[dict(t=100,p=.30,side='no',qty=20,id='a'),
                dict(t=101,p=.38,side='no',qty=2,id='b'),
                dict(t=102,p=.37,side='no',qty=3,id='c'),
                dict(t=103,p=.35,side='yes',qty=4,id='d'),
                dict(t=104,p=.41,side='yes',qty=5,id='e'),
                dict(t=160,p=.30,side='no',qty=20,id='f')]
        x=print_evidence(self.e,trades,.38,.43)
        self.assertEqual(x['passive_at_or_better_volume'],5)
        self.assertEqual(x['passive_through_volume'],3)
        self.assertEqual(x['immediate_buy_volume'],9)
    def test_no_side(self):
        e=dict(self.e,side='no',ask=.62,market=.60)
        x=print_evidence(e,[dict(t=101,p=.65,side='yes',qty=2,id='a')],.58,.63)
        self.assertEqual(x['passive_through_volume'],2)
    def test_missing_is_not_zero(self):
        x=audit_event(self.e,self.q,None,.01)
        self.assertIsNone(x['passive_print_through'])
        self.assertTrue(x['passive_quote_through'])
        self.assertFalse(x['passive_quote_worst'])
        report=route_report([x],'passive_print_through')
        self.assertEqual(report['missing'],1)
        self.assertEqual(report['supported'],0)
        self.assertIsNone(report['mean_net_per_known_proposal'])
    def test_zero_known_prints(self):
        x=audit_event(self.e,self.q,[],.01)
        self.assertFalse(x['passive_print_through'])
        report=route_report([x],'passive_print_through')
        self.assertEqual(report['missing'],0)
        self.assertEqual(report['mean_net_per_known_proposal'],0)
    def test_duplicate_print_rejected(self):
        t=dict(t=101,p=.37,side='no',qty=3,id='a')
        with self.assertRaises(ValueError): print_evidence(self.e,[t,t],.38,.43)
    def test_adverse_selection_and_cost(self):
        t=[dict(t=101,p=.37,side='no',qty=3,id='a')]
        a=audit_event(self.e,self.q,t,.01)
        b=audit_event(dict(self.e,ticker='L',won=0),self.q,[],.01)
        r=route_report([a,b],'passive_print_through')
        self.assertEqual(r['supported'],1)
        self.assertEqual(r['win_rate_supported'],1)
        self.assertEqual(r['win_rate_unsupported'],0)
        self.assertAlmostEqual(r['pnl'],10*(1-.39)-.17)
        self.assertAlmostEqual(r['mean_net_per_known_proposal'],r['pnl']/20)
