import unittest

class TestVwapDisplacement(unittest.TestCase):
    def test_reads_vwap_minus_fresh_not_momentum(self):
        from king_vwap_displacement import displacement
        flow=[0.]*24
        flow[0]=-.025;flow[16]=.075;flow[4]=.4;flow[20]=-.4
        self.assertEqual(displacement(flow),{'vwap15':-.025,'vwap60':.075})
    def test_rejects_invalid_price_displacement(self):
        from king_vwap_displacement import displacement
        flow=[0.]*24;flow[16]=1.01
        with self.assertRaises(ValueError):displacement(flow)
