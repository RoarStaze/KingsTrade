import unittest
from datetime import datetime,timedelta,timezone
from king_joint_replication import verify_prior, validate_time, replication_features

class JointReplicationTests(unittest.TestCase):
    def test_exact_reproduction_required(self):
        model=(8,'support','conditional')
        report={'results':{'validation':{'print_reference':{'daily_net':{'1':2.}}}}}
        actual={'results':{'validation':{'print_reference':{'daily_net':{1:2.}}}}}
        self.assertEqual(verify_prior(report,actual,{'print_reference':model}),model)
        actual['results']['validation']['print_reference']['daily_net'][1]=3.
        with self.assertRaises(ValueError):verify_prior(report,actual,{'print_reference':model})
    def test_protected_and_outside_date_refused(self):
        c=datetime(2026,11,28,12,tzinfo=timezone.utc)
        validate_time(c,c-timedelta(minutes=8),c+timedelta(minutes=1))
        with self.assertRaises(ValueError):validate_time(c,c-timedelta(minutes=8),datetime(2026,12,3,tzinfo=timezone.utc))
        with self.assertRaises(ValueError):validate_time(c,c-timedelta(minutes=4),c+timedelta(minutes=1))
    def test_replication_baseline_has_no_external_feature_values(self):
        a=replication_features([.2,.1,.3,.04],.001,.0001,1.,2.,'yes',.4)
        self.assertEqual(len(a['x']),8)
