import unittest
from king_selected import fit_penalties, adjusted, replay_veto, split_calibration, tape
from king_conditional import replay

def selected(i,p=.8,y=0,support=True):
    t=100000+i*86400
    return dict(ticker=str(i),observed=t,settled=t+600,horizon=5,
        trade=dict(side='yes',limit=.6,price=.63,quantity=10,fee=.17,cost=6.47,
            probability=p,support_probability=.7,edge=p-.647,expected_total=.7*(p-.647)*10),
        support=support,won=y)

class SelectedTests(unittest.TestCase):
    def test_fit_uses_supported_selected_contracts_only(self):
        rows=[selected(i,.8,0) for i in range(60)]+[selected(60+i,.8,1,False) for i in range(60)]
        tab=fit_penalties(rows,10**9)
        self.assertEqual(tab['global']['markets'],60)
        self.assertAlmostEqual(tab['global']['mean'],.8)
        self.assertAlmostEqual(adjusted(rows[0],tab,'global_mean'),0.)
    def test_future_settlement_rejected(self):
        with self.assertRaises(ValueError): fit_penalties([selected(0)],100600)
    def test_missing_fit_evidence_abstains(self):
        self.assertIsNone(adjusted(selected(0),fit_penalties([selected(0)],10**9),'global_mean'))
    def test_no_upward_correction(self):
        rows=[selected(i,.6,1) for i in range(60)]
        self.assertAlmostEqual(adjusted(rows[0],fit_penalties(rows,10**9),'group_upper'),.6)
    def test_veto_never_replaces_rejected_contract(self):
        e=selected(0); tab=fit_penalties([selected(i) for i in range(60)],10**9)
        r=replay_veto([e],{e['observed']//86400},tab,'global_mean',.01)
        self.assertEqual(r['trades'],0)
        self.assertEqual(r['vetoed'],1)
        self.assertEqual(r['pnl'],0.)
    def test_raw_tape_preserves_original_replay(self):
        r=dict(ticker='a',observed=100,settled=600,horizon=5,outcome=True,
          target={'yes':.52,'no':.51},passive_next={'yes':{'low':.47,'high':.48}})
        opts=[[('yes',.49,.8,.8)]]
        ts=tape([r],opts,.01,'through')
        got=replay_veto(ts,{0},{},'raw',.01)
        expected=replay([r],opts,{0},.01,.01,'through')
        self.assertEqual(got['trades'],1)
        self.assertEqual(got['trades'],expected['trades'])
        self.assertAlmostEqual(got['pnl'],expected['pnl'])
    def test_split_embargo_and_group_integrity(self):
        rows=[dict(ticker=str(i),observed=1000+i*1000,settled=1500+i*1000) for i in range(10)]
        rows.append(dict(ticker='5',observed=6100,settled=7500))
        a,b,cut=split_calibration(rows)
        self.assertFalse({r['ticker'] for r in a}&{r['ticker'] for r in b})
        self.assertTrue(all(r['settled']<cut for r in a))
        self.assertTrue(all(r['observed']>=cut for r in b))
