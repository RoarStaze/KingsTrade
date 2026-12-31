import unittest
from king_daily_checkpoints import replay_daily

def opt(supported,won=1):
    return dict(side='yes',p=.9,s=1.,cost=.5,qty=.2,debit=.1,price=.49,supported=supported,won=won)
def pair(close,early,late,receipt=None):
    return [dict(close=close,receipt=receipt or close+1,at=close-h,options=o) for h,o in ((480,early),(240,late))]
class DailyCheckpointTests(unittest.TestCase):
    def test_first_intent_never_retries(self):
        x=pair(1000,[opt(False)],[opt(True)])
        self.assertEqual(replay_daily([x],(0,1))['supported'],0)
        self.assertEqual(replay_daily([x],(1,))['pnl'],.1)
    def test_pending_position_blocks_early_but_not_later(self):
        a=pair(1000,[opt(True)],[],receipt=1900)
        b=pair(2300,[opt(True)],[opt(True)])
        r=replay_daily([a,b],(0,1))
        self.assertEqual(r['intents_by_horizon'],{'480':1,'240':1})
