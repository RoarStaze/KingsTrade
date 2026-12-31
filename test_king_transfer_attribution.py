import unittest
from king_transfer_attribution import verify_tape,without_day

class TransferAttributionTests(unittest.TestCase):
 def test_reconcile(self):
  a=dict(intents=2,supported=1,wins=1,pnl=.1111,spent=.09,expected=.03)
  verify_tape(a,a)
  for k in a:
   with self.assertRaises(ValueError):verify_tape(a,dict(a,**{k:a[k]+1}))
 def test_empty_and_day_removal(self):
  self.assertEqual(without_day(.5,{0:.3,1:.2,2:0}),[.2,.5])
  with self.assertRaises(ValueError):without_day(0,{})
