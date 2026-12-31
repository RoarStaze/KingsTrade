import unittest
class RevisionForecastTest(unittest.TestCase):
    def test_no_side_inverted_to_yes(self):
        from king_revision_forecast import design
        features={'no':(-1.,-.8,-.4,.3,-.2,-.1,-.3)}
        self.assertEqual(design(features,True),[1.,-.19999999999999996,.4,.2,.1,.3])
    def test_current_only_does_not_use_revisions(self):
        from king_revision_forecast import design
        self.assertEqual(design({'yes':(1.,.8,.4,.7,.2,.1,.3)},False)[3:],[0.,0.,0.])
    def test_labels_are_market_level_not_support(self):
        from king_revision_forecast import label
        row={'options':[{'side':'yes','won':1,'supported':False},{'side':'no','won':0,'supported':True}]}
        self.assertEqual(label(row),1)
        row['options'][1]['won']=1
        with self.assertRaises(ValueError):label(row)
