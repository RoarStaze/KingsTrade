import unittest
from king_paired_joint import replay_pairs

def row(at,close,options,receipt=None):
    return dict(at=at,close=close,receipt=receipt or close+1,options=options)
def option(**kw):
    return dict(dict(side='yes',p=.8,s=.9,cost=.5,supported=True,won=1),**kw)

class PairedJointTests(unittest.TestCase):
    def test_first_proposal_never_retries_unsupported(self):
        pair=(row(100,580,[option(supported=False)]),row(340,580,[option()]))
        r=replay_pairs([pair],(0,1))
        self.assertEqual(r['intents'],1);self.assertEqual(r['supported'],0);self.assertEqual(r['pnl'],0.)
        self.assertEqual(r['intents_by_horizon'],{480:1})
    def test_later_opportunity_if_no_earlier_proposal(self):
        pair=(row(100,580,[option(p=.51)]),row(340,580,[option()]))
        r=replay_pairs([pair],(0,1))
        self.assertEqual(r['intents_by_horizon'],{240:1});self.assertEqual(r['pnl'],5.)
    def test_delayed_receipt_blocks_next_market_until_release(self):
        first=(row(100,580,[option()],receipt=1200),row(340,580,[option()],receipt=1200))
        second=(row(1000,1480,[option()]),row(1240,1480,[option()]))
        r=replay_pairs([first,second],(0,1))
        self.assertEqual(r['intents_by_horizon'],{480:1,240:1});self.assertEqual(r['pnl'],10.)
    def test_mismatched_pair_rejected(self):
        with self.assertRaises(ValueError):replay_pairs([(row(100,580,[]),row(340,581,[]))],(0,1))
