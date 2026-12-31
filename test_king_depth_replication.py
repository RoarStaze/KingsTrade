import copy,unittest
from king_depth_replication import frozen_models, REPLICATION_BLOCKS
from king_depth_context import expected_hours,run

class ReplicationTests(unittest.TestCase):
    def fixture(self):
        return dict(models={'market':None,'path':[[0]*4,[1]*4],'book_pressure':[[0]*8,[1]*8]})
    def test_exact_frozen_match_required(self):
        a=self.fixture();b=copy.deepcopy(a)
        self.assertEqual(len(frozen_models(a,b)['book_pressure'][0]),8)
        b['models']['path'][0][0]=.01
        with self.assertRaises(ValueError):frozen_models(a,b)
    def test_invalid_scale_rejected(self):
        a=self.fixture();a['models']['path'][1][0]=0
        with self.assertRaises(ValueError):frozen_models(a,a)
    def test_replication_calendar_never_used_for_fitting(self):
        self.assertEqual(len(expected_hours(REPLICATION_BLOCKS)),265)
        with self.assertRaises(ValueError):run(None,None,None,None,REPLICATION_BLOCKS)
