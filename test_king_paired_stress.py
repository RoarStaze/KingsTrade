import unittest
from king_paired_stress import stress

class StressTests(unittest.TestCase):
    def test_only_supported_units_charged_and_all_days_retained(self):
        pairs=[({'close':i*86400},) for i in range(6)]
        e=[dict(day=0,net=4.,qty=10,supported=True),dict(day=1,net=0.,qty=10,supported=False)]
        out=stress(pairs,e)
        self.assertEqual(out['0.05']['net'],3.5)
        self.assertEqual(len(out['0.05']['daily_net']),6)
        self.assertEqual(out['0.05']['leave_one_day_out'],[0.,3.5])
        self.assertEqual(out['0.05']['interval']['days'],6)
    def test_small_day_count_has_no_interval(self):
        p=[({'close':i*86400},) for i in range(4)]
        self.assertIsNone(stress(p,[])['0.0']['interval'])
