import unittest
from datetime import datetime,timezone
from king_explicit_micro_compare import validate_grid
from king_aug_explicit_compare import august_calendar, validate_lighter, LIGHTER_FEATURE_SHA, training_before, append_features

class AugustExplicitTest(unittest.TestCase):
    def test_grid_horizon_mismatch(self):
        t=datetime(2026,8,1,tzinfo=timezone.utc).timestamp()
        d=dict(day='2026-08-01',source_manifest_sha='abc',source_clock='block_time proxy not receipt',checkpoint_seconds=480,cutoff_lag_seconds=17,features={str(t):[0.]*6})
        self.assertEqual(validate_grid(d,'2026-08-01','abc',checkpoint_seconds=480),{t:[0.]*6})
        with self.assertRaises(ValueError):
            validate_grid(d,'2026-08-01','abc')
        self.assertEqual(august_calendar()[0],'2026-08-01')
        self.assertEqual(august_calendar()[-1],'2026-08-22')
        self.assertEqual(len(august_calendar()),22)
    def test_lighter_grid_and_identity(self):
        from king_aug_explicit_compare import LIGHTER_SOURCE_SHA,LIGHTER_IDENTITY_SHA,AUG
        t=datetime(2026,8,1,tzinfo=timezone.utc).timestamp()
        d=dict(source_sha=LIGHTER_SOURCE_SHA,identity_sha=LIGHTER_IDENTITY_SHA,normalized_sha=AUG[1],cutoff_lag_seconds=17,features={str(t):[0.]*6})
        self.assertEqual(validate_lighter(d),{t:[0.]*6})
        for key,value in [('identity_sha','bogus'),('cutoff_lag_seconds',0),('features',{str(t-900):[0.]*6}),('features',{str(t+1):[0.]*6})]:
            with self.assertRaises(ValueError):
                validate_lighter(dict(d,**{key:value}))
    def test_receipt_embargo_rejects_boundary(self):
        t=1785542400
        self.assertEqual(training_before([dict(close=t-3600,receipt=t-1801),dict(close=t-3600,receipt=t-1800),dict(close=t,receipt=t-1801)],t),[dict(close=t-3600,receipt=t-1801)])
    def test_side_signs_no_mutation(self):
        base=dict(close=1,options=[dict(side='yes',x=[0]*8),dict(side='no',x=[1]*8)])
        r=append_features(base,[.01,.02,.03,.1,.2,.3])
        self.assertEqual(r['options'][0]['x'][-6:],[.01,.02,.03,.1,.2,.3])
        self.assertEqual(r['options'][1]['x'][-6:],[-.01,-.02,-.03,-.1,-.2,-.3])
        self.assertEqual(len(base['options'][0]['x']),8)
