import unittest
from residual import join_quotes, split_rows, probability, inputs, fit_models

class ResidualTests(unittest.TestCase):
    def test_exact_join(self):
        m=[dict(ticker='a',observed=100),dict(ticker='b',observed=100)]
        q=[dict(ticker='a',observed=100,quote_ts=40,up_ask=.6,down_ask=.41)]
        self.assertEqual([r['ticker'] for r in join_quotes(m,q)],['a'])
    def test_bad_quotes(self):
        m=[dict(ticker='a',observed=100)]
        q=dict(ticker='a',observed=100,quote_ts=100,up_ask=.6,down_ask=.41)
        self.assertEqual(join_quotes(m,[q]),[])
        q['quote_ts']=40; q['down_ask']=.2
        self.assertEqual(join_quotes(m,[q]),[])
    def test_duplicate_quote(self):
        q=dict(ticker='a',observed=100,quote_ts=40,up_ask=.6,down_ask=.41)
        with self.assertRaises(ValueError): join_quotes([], [q,q])
    def test_embargo(self):
        rows=[dict(observed=i*100,settled=i*100+50) for i in range(500)]
        rows[299]['settled']=30000
        tr,va,te=split_rows(rows)
        self.assertEqual(len(tr),299)
        self.assertLess(max(r['settled'] for r in tr),min(r['observed'] for r in va))
        self.assertLess(max(r['settled'] for r in va),min(r['observed'] for r in te))
    def test_clip(self):
        self.assertAlmostEqual(probability(.9,.9),.999)
        self.assertAlmostEqual(probability(.5,-.9),.3)
    def test_inputs(self):
        r=dict(x=[.6,.01,.02,.03,.04,.05,.06,.07],up_ask=.61,down_ask=.41)
        self.assertEqual(len(inputs(r)),13)
    def test_fit(self):
        rows=[dict(x=[.5,0,.01,0,0,0,0,.01],up_ask=.51,down_ask=.51,outcome=i%2) for i in range(100)]
        models=fit_models(rows)
        for m in models.values(): self.assertAlmostEqual(float(m.predict([inputs(rows[0])])[0]),0,places=5)
