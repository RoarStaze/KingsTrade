import unittest
from king_session_intercept import session,fit_session,session_probability
class SessionInterceptTest(unittest.TestCase):
    def test_fixed_utc_and_pooled_fit(self):
        self.assertEqual([session(x) for x in (0,21599,21600,43200,64800,86400)],[0,0,1,2,3,0])
        x=[0.]*400;t=[i*21600 for i in range(4) for j in range(100)]
        y=[1]*70+[0]*30+[1]*30+[0]*70+[1]*50+[0]*50+[1]*50+[0]*50
        m=fit_session(x,y,t)
        self.assertGreater(session_probability(0,0,m),.5)
        self.assertLess(session_probability(0,21600,m),.5)
