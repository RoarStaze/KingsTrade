import unittest
from datetime import datetime, timezone, timedelta
from types import SimpleNamespace
from king_checkpoint_replay import replay

class CheckpointReplayTest(unittest.TestCase):
    def pair(self, later_price='.25', early_support=True):
        close=datetime(2026,7,1,12,tzinfo=timezone.utc)
        def row(seconds,price,supported):
            return (SimpleNamespace(ticker='M',close=close,checkpoint=close-timedelta(seconds=seconds),receipt=close+timedelta(seconds=1),y=1),None,None,None,
                    {'last':{'yes':price},'post':{'yes':[[price,'10']] if supported else [],'no':[]}})
        return row(480,'.25',early_support),row(240,later_price,True)

    def test_first_intent_never_retries_when_support_missing(self):
        result=replay([self.pair(early_support=False)], {'480':[.8],'240':[.9]}, (0,1))
        self.assertEqual((result['intents'],result['supported'],result['pnl']),(1,0,0))
        self.assertEqual(result['intents_by_horizon'],{'480':1})

    def test_later_only_after_no_early_intent(self):
        result=replay([self.pair()],{'480':[.25],'240':[.9]},(0,1))
        self.assertEqual((result['intents'],result['supported'],result['wins']),(1,1,1))
        self.assertEqual(result['intents_by_horizon'],{'240':1})
        self.assertAlmostEqual(result['pnl'],10-result['spent'])
        self.assertGreater(result['fees'],0)

    def test_no_double_count_even_if_both_supported(self):
        result=replay([self.pair()],{'480':[.8],'240':[.9]},(0,1))
        self.assertEqual((result['intents'],result['supported']),(1,1))
        self.assertEqual(result['intents_by_horizon'],{'480':1})

    def test_missing_evidence_is_not_zero_support(self):
        pair=self.pair();del pair[0][4]['post']
        with self.assertRaises(ValueError): replay([pair],{'480':[.8],'240':[.9]},(0,1))

if __name__=='__main__': unittest.main()
