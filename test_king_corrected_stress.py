import unittest
from king_corrected_stress import reconcile, verify_digests
from pathlib import Path
import tempfile

class CorrectedStressTests(unittest.TestCase):
    def test_reconciliation_checks_counts_and_costs(self):
        t=dict(intents=3,supported=2,wins=1,net=.10500000000001,modeled_expected=1.25,spent=19.895)
        r=dict(intents=3,supported=2,wins=1,pnl=.105,expected=1.25,spent=19.895)
        reconcile(t,r)
        for k in ('intents','supported','wins','pnl','expected','spent'):
            with self.assertRaises(ValueError):reconcile(t,dict(r,**{k:r[k]+1}))
    def test_prior_hash_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            a=Path(d)/'a';b=Path(d)/'b';a.write_text('{}');b.write_text('{}')
            with self.assertRaises(ValueError):verify_digests(a,b)
