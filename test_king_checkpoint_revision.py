import unittest
class CheckpointRevisionTest(unittest.TestCase):
    def fixture(self):
        a=dict(close=1000,at=520,receipt=1050,options=[dict(side='no',price=.41,x=[-.5,0,0,0,-.6,0,0,0],supported=True,won=0)])
        b=dict(close=1000,at=760,receipt=1050,options=[dict(side='yes',price=.71,x=[.8,0,0,0,.9,.73,0,1],supported=True,won=1)])
        return a,b
    def test_earlier_opposite_side_and_revisions(self):
        from king_checkpoint_revision import index_revisions,transform
        a,b=self.fixture()
        idx=index_revisions([('ticker',None,[a,b])])
        x=transform([b],idx,True)[0]['options'][0]['x']
        self.assertAlmostEqual(x[5],__import__('math').log(.7/.3)-__import__('math').log(.6/.4))
        self.assertAlmostEqual(x[6],.3)
        self.assertAlmostEqual(x[7],.3)
        self.assertEqual(transform([b],idx,False)[0]['options'][0]['x'][5:],[0.,0.,0.])
    def test_earlier_label_and_support_not_features(self):
        from king_checkpoint_revision import index_revisions
        a,b=self.fixture();old=index_revisions([('x',None,[a,b])])
        a['options'][0].update(supported=False,won=1)
        self.assertEqual(old,index_revisions([('x',None,[a,b])]))
    def test_reject_unmatched_clock(self):
        from king_checkpoint_revision import index_revisions
        a,b=self.fixture();a['at']=521
        with self.assertRaises(ValueError):index_revisions([('x',None,[a,b])])
