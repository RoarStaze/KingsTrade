import unittest
from king_source_identity import infer_market

class SourceIdentityTests(unittest.TestCase):
 def test_unique_price_scale_and_ambiguity(self):
  marks={i:60000.+i for i in range(24)}
  agg={1:[(h,p*10,10) for h,p in marks.items()],2:[(h,p*.1,10) for h,p in marks.items()]}
  a=infer_market(agg,marks)
  self.assertEqual(a['status'],'UNIQUE_INFERRED_MATCH');self.assertEqual(a['hits'][0]['market_id'],1)
  agg[3]=[(h,p*100,10) for h,p in marks.items()]
  self.assertEqual(infer_market(agg,marks)['status'],'AMBIGUOUS_OR_UNAVAILABLE')
 def test_missing_hours_no_inference(self):
  self.assertEqual(infer_market({1:[(1,600000,1)]},{1:60000})['status'],'AMBIGUOUS_OR_UNAVAILABLE')
