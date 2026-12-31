import unittest
import numpy as np
class RobustMonthAnchorTest(unittest.TestCase):
    def test_equal_month_and_smooth_worst_month_gradient(self):
        from king_robust_month_anchor import group_objective
        from scipy.optimize import approx_fprime
        z=np.array([[1.,.2],[1.,-.4],[1.,.7],[1.,-.3]])
        y=np.array([1.,0.,0.,1.]);base=np.array([.1,-.2,.5,.3])
        w=np.array([1.,1.,.5,.5]);g=np.array([0,0,1,1])
        for beta in (0.,20.):
            b=np.array([.02,-.05])
            v,d=group_objective(b,z,y,base,w,g,beta)
            np.testing.assert_allclose(d,approx_fprime(b,lambda u:group_objective(u,z,y,base,w,g,beta)[0],1e-7),rtol=2e-5,atol=6e-6)
