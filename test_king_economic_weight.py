import unittest
class EconomicWeightTest(unittest.TestCase):
    def test_weight_tilt_preserves_total_mass(self):
        from king_economic_weight import economic_weights
        self.assertEqual(economic_weights([1.,1.],[1.,2.],0),[1.,1.])
        self.assertEqual(economic_weights([1.,1.],[1.,2.],2),[.4,1.6])
    def test_invalid_quantity_rejected(self):
        from king_economic_weight import economic_weights
        with self.assertRaises(ValueError):economic_weights([1.],[0.],1)
        with self.assertRaises(ValueError):economic_weights([1.],[11.],2)
