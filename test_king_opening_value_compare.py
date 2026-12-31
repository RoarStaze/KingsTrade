import unittest
from king_opening_value_compare import add_reference,validate_reference
from king_explicit_micro_compare import calendar,times
from king_aug_explicit_compare import JULY_EXPLICIT_SHA

class OpeningValueCompareTest(unittest.TestCase):
    def test_reference_sign(self):
        r=dict(options=[dict(side='yes',x=[0]*14),dict(side='no',x=[1]*14)])
        new=add_reference(r,.02)
        self.assertEqual([o['x'][-1] for o in new['options']],[.02,-.02])
        self.assertEqual(len(r['options'][0]['x']),14)
    def test_reference_calendar_and_clocks(self):
        cal=calendar();t=min(times(cal[0]))
        d=dict(source_grid_manifest_sha=JULY_EXPLICIT_SHA,checkpoint_seconds=240,opening_seconds=900,lag_seconds=17,window_samples=12,window_step_seconds=5,max_age_seconds=10,source_clock='block_time proxy not receipt',
               cover={day:dict(projected_hours=25,valid_taker_rows=100,reference_closes=int(day==cal[0])) for day in cal},features={str(t):.001})
        self.assertEqual(validate_reference(d,JULY_EXPLICIT_SHA,240,cal),{t:.001})
        for k,v in [('lag_seconds',0),('checkpoint_seconds',480),('features',{str(t+1):.001}),('features',{str(t):float('nan')})]:
            with self.assertRaises(ValueError):validate_reference(dict(d,**{k:v}),JULY_EXPLICIT_SHA,240,cal)
