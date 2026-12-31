import unittest
from king_explicit_micro_compare import validate_grid,calendar
from datetime import datetime,timezone
class ExplicitMicroTest(unittest.TestCase):
    def test_exact_grid(self):
        t=datetime(2026,7,1,tzinfo=timezone.utc).timestamp()
        f=validate_grid({'day':'2026-07-01','source_manifest_sha':'abc','source_clock':'block_time proxy not receipt','checkpoint_seconds':240,'cutoff_lag_seconds':17,'features':{str(t):[0.,.01,-.01,0.3,-1.,1.]}},'2026-07-01','abc')
        self.assertEqual(len(f),1)
        self.assertEqual(len(calendar()),20)
    def test_invalid_values_and_clock(self):
        t=datetime(2026,7,1,tzinfo=timezone.utc).timestamp()
        for x,v in [(t+1,[0.]*6),(t,[0.,0.,0.,1.1,0.,0.]),(t,[0.]*5),(t,[float('nan'),0.,0.,0.,0.,0.])]:
            with self.assertRaises(ValueError):
                validate_grid({'day':'2026-07-01','source_manifest_sha':'abc','source_clock':'block_time proxy not receipt','checkpoint_seconds':240,'cutoff_lag_seconds':17,'features':{str(x):v}},'2026-07-01','abc')
