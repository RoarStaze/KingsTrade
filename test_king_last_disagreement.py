import unittest,math
class LastDisagreementTest(unittest.TestCase):
    def test_difference_is_signed_fresh_minus_side_last(self):
        from king_last_disagreement import design
        x=design({'price':.21,'x':[0.]+[1.]*7},True)
        self.assertAlmostEqual(x[0],math.log(.2/.8))
        self.assertAlmostEqual(x[1],-x[0])
        self.assertEqual(x[2:],[0.]*6)
