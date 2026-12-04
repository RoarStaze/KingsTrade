import unittest
from king_forward_automation import permit, reserve, finish, progress

DAY=86400
def state(now=DAY*20000):
    return dict(version=1,started=now,sessions=[],active=None)
def report(pilot=1,hold=0,settled=0,blocked=False,pending=0):
    return dict(version='forward-v2',pilot=dict(markets=pilot,healthy_windows=pilot,settled=pilot,samples=353,paired_samples=349),
        holdout=dict(markets=hold,settled=settled,target=1000),pilot_blocked=blocked,pending=pending)
class AutomationTests(unittest.TestCase):
    def test_private_repository_is_not_automated(self):
        self.assertEqual(permit(state(),report(),DAY*20000,False,0),'NONPUBLIC_REPOSITORY')
    def test_terminal_and_blocked_stop(self):
        self.assertEqual(permit(state(),report(blocked=True),DAY*20000,True,0),'PILOT_BLOCKED')
        self.assertEqual(permit(state(),report(20,1000,1000),DAY*20000,True,0),'COMPLETE')
    def test_archive_budget(self):
        self.assertEqual(permit(state(),report(),DAY*20000,True,512*1024*1024),'ARCHIVE_LIMIT')
    def test_reservation_survives_interruption(self):
        s=reserve(state(),DAY*20000,'a',105)
        s=reserve(s,DAY*20000+7200,'b',105)
        self.assertEqual(s['sessions'][0]['status'],'INTERRUPTED')
        self.assertEqual(s['active'],'b')
        self.assertEqual(len(s['sessions']),2)
    def test_daily_cap_counts_failed_sessions(self):
        s=state(); now=s['started']
        for i in range(12):
            s=reserve(s,now+i*600,str(i),30)
            s=finish(s,str(i),now+i*600+1,'FAILED')
        self.assertEqual(permit(s,report(),now+7200,True,0),'DAILY_LIMIT')
    def test_cooldown_after_three_failures(self):
        s=state(); now=s['started']
        for i in range(3):
            s=reserve(s,now+i*600,str(i),30)
            s=finish(s,str(i),now+i*600+1,'FAILED')
        self.assertEqual(permit(s,report(),now+1800,True,0),'COOLDOWN')
        self.assertEqual(permit(s,report(),now+8*3600,True,0),'READY')
    def test_pending_settlement_not_complete(self):
        self.assertEqual(permit(state(),report(20,1000,999,pending=1),DAY*20000,True,0),'READY')
    def test_progress_hides_holdout_performance(self):
        r=report(20,3,2,pending=1); r['holdout']['report']={'pnl':-99}
        p=progress(state(),r,DAY*20000,123,'READY')
        self.assertEqual(p['holdout']['markets'],3)
        self.assertNotIn('report',p['holdout'])
        self.assertEqual(p['archive_bytes'],123)
