import unittest
from meta import partition, feature, choose, allowed

class MetaTests(unittest.TestCase):
    def test_partition(self):
        rows=[dict(observed=i*100,settled=i*100+10) for i in range(500)]
        rows[199]['settled']=20000
        blocks=partition(rows)
        self.assertEqual(len(blocks),4)
        self.assertEqual(len(blocks[0][0]),199)
        for history, block in blocks:
            self.assertLess(max(r['settled'] for r in history),min(r['observed'] for r in block))
        self.assertLess(max(r['observed'] for r in blocks[2][1]),min(r['observed'] for r in blocks[3][1]))
    def test_feature_no_outcome(self):
        r=dict(x=[.6,.01,.02,.03,.04,.05,.06,.07],up_ask=.61,down_ask=.41,outcome=0)
        t=dict(side='yes',price=.62,cost=6.4,quantity=10,edge=.1)
        self.assertEqual(feature(r,.8,.7,t),feature(dict(r,outcome=1),.8,.7,t))
    def test_side_orientation(self):
        r=dict(x=[.6,.01,.02,.03,.04,.05,.06,.07],up_ask=.61,down_ask=.41)
        t=dict(side='no',price=.42,cost=4.4,quantity=10,edge=.1)
        self.assertAlmostEqual(feature(r,.2,.3,t)[0],.8)
    def test_cost_gate(self):
        t=dict(cost=6.5,quantity=10)
        self.assertFalse(allowed(.64,t,0))
        self.assertTrue(allowed(.70,t,.02))
        self.assertTrue(allowed(.1,t,None))
    def test_keep_incumbent(self):
        self.assertIsNone(choose({None:dict(pnl=10,trades=100),0:dict(pnl=8,trades=80),.02:dict(pnl=50,trades=10)}))
    def test_select(self):
        self.assertEqual(choose({None:dict(pnl=10,trades=100),0:dict(pnl=15,trades=60),.02:dict(pnl=20,trades=50)}),.02)
