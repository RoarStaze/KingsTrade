import unittest
import numpy as np
from structural import state, realized_path, proxy_average, probability, library, paired_ci

def data(n=60):
    return {i*60:dict(t=i*60,end=(i+1)*60,close=100*(1.001**i)) for i in range(n)}

class StructuralTests(unittest.TestCase):
    def test_state_no_future(self):
        a=data(); b=dict(a); b[1800]=dict(t=1800,end=1860,close=1000)
        self.assertEqual(state(a,1800,100),state(b,1800,100))
    def test_missing_past(self):
        a=data(); del a[1740]
        self.assertIsNone(state(a,1800,100))
    def test_path_requires_completed_future(self):
        self.assertIsNone(realized_path(data(),1800,2279))
        self.assertEqual(len(realized_path(data(),1800,2280)),8)
    def test_average_not_terminal(self):
        self.assertAlmostEqual(proxy_average(np.array([[0.,0.,0.,0.,0.,0.,0.,np.log(2)]]))[0],1.5)
    def test_probability_monotone(self):
        paths=np.array([[0.]*8,[.01]*8,[-.01]*8])
        self.assertGreater(probability(paths,100,95),probability(paths,100,105))
    def test_library_embargo(self):
        rows=[dict(observed=1800,settled=2280,strike=100),dict(observed=1860,settled=2340,strike=100)]
        self.assertEqual(len(library(rows,data(),2340)),1)
    def test_paired_ci_constant(self):
        r=[dict(observed=i*86400) for i in range(5)]
        a=paired_ci(r,[.01]*5)
        self.assertAlmostEqual(a['low'],.01)
        self.assertAlmostEqual(a['high'],.01)
