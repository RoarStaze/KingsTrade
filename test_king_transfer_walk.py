import unittest
from king_transfer_walk import reconcile

class TransferWalkTests(unittest.TestCase):
 def test_tape_reconciliation(self):
  a=dict(intents=1,supported=1,wins=0,pnl=-.1,spent=.1,expected=.01)
  reconcile(a,a)
  for k in a:
   with self.assertRaises(ValueError):reconcile(a,dict(a,**{k:a[k]+1}))
