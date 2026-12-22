import unittest

from device_profile_runtime.simulation_time.clock import SimulationClock
from device_profile_runtime.simulation_time.performance import Performance

MS = 1_000_000


class ClockTests(unittest.TestCase):
    def test_fractional_time_before_and_after_change(self):
        c = SimulationClock()
        self.assertEqual(c.advance(9000 * MS, 100), 0)
        self.assertEqual(c.advance(9001 * MS, 100), 0)
        self.assertEqual(c.advance(9002 * MS, 200), 1)
        self.assertEqual(c.advance(9004 * MS, 50), 2)
        self.assertEqual(c.advance(9004 * MS, 50), 2)
        self.assertEqual(c.advance(9024 * MS, 10), 3)
        for i in range(1, 10001):
            c.advance(9024 * MS + i * 999999, 170)
        self.assertEqual((c.target - 3, c.remainder), divmod(999999 * 10000 * 170, 200000000))

    def test_measurement_uses_wall_time(self):
        p = Performance()
        for i in range(12):
            p.observe(i*100*MS, i*149, i*4200)
        self.assertEqual((p.achieved, p.cost_us), (298, 42000))
        p.observe(1200*MS, 1700, 50000, changed=True)
        p.observe(1299*MS, 1750, 51000)
        self.assertEqual(p.achieved, 0)
        p.observe(1300*MS, 1750, 51000)
        self.assertEqual((p.achieved, p.cost_us), (100, 1000))
        self.assertIsNone(p.warning_since)

    def test_latest_old_enough_send_and_uninterrupted_delay(self):
        p = Performance()
        p.sent(0, 1500)
        p.sent(40*MS, 1520)
        p.observe(100*MS-1, 1499, 0)
        self.assertIsNone(p.warning_since)
        p.observe(100*MS, 1499, 0, changed=True)
        self.assertEqual(p.warning_since, 100*MS)
        p.observe(137*MS, 1500, 0)
        self.assertIsNone(p.warning_since)
        p.observe(140*MS, 1519, 0)
        p.sent(200*MS, 1525)
        self.assertFalse(p.observe(1100*MS, 1519, 0, changed=True))
        self.assertFalse(p.observe(1140*MS-1, 1519, 0))
        self.assertTrue(p.observe(1140*MS, 1519, 0))
        self.assertEqual(len(p.history), 1)
