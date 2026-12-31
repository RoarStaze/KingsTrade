import unittest
from king_transfer import weighted_examples,add_horizon,aux_eligible

def row(supported=True):
 return dict(options=[dict(x=[1.,0.,0.,0.,0.,.5,0.,0.],supported=supported,won=1),dict(x=[-1.,0.,0.,0.,0.,.6,0.,0.],supported=False,won=0)])
class TransferTests(unittest.TestCase):
 def test_equal_horizon_mass(self):
  a=[add_horizon(row(),480)]*7;b=[add_horizon(row(),240)]*2
  for c in (False,True):
   x,y,w=weighted_examples(a,b,c)
   n=7 if c else 14
   self.assertAlmostEqual(sum(w[:n]),1.)
   self.assertAlmostEqual(sum(w[n:]),1.)
   self.assertEqual(x[0][-3:], [1.,1.,.5])
   self.assertEqual(x[n][-3:], [0.,0.,0.])
 def test_prior_guard(self):
  from king_paired_walkforward import ts
  cut=ts('2026-07-01')
  self.assertTrue(aux_eligible(dict(close=cut-900,receipt=cut-1801)))
  self.assertFalse(aux_eligible(dict(close=cut-900,receipt=cut-1800)))
  self.assertFalse(aux_eligible(dict(close=cut,receipt=cut+1)))
