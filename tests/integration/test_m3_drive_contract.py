"""RF-029 stage 3. OD -> packet -> native wrapper -> packet -> OD, offline."""
from dataclasses import replace
import math
import unittest

from fmu_runtime_emulator.simulation_runtime import Simulation
from tests.dtc.test_dtc_drive import DriveFixture
from tests.m3.test_emulator_models import mixed, native


@native
class ExternalDriveTests(DriveFixture, unittest.TestCase):
    def open_models(self, *specs):
        self.sim = self.enterContext(Simulation(specs))
        self.assertEqual(self.sim.names, tuple(self.runtime.drives))
        for i, speed in enumerate((50, 100_000)):
            self.sdo(i, 0x6081, "I", speed)

    def step(self, x, r):
        self.send(x, r)
        image = self.link.r.latest
        self.assertTrue(self.sim.advance(image.step, image.rows))
        self.publish(*self.sim.rows)
        self.now += 2_000_000
        return self.sim.rows

    def test_linear_rotary_native_round_trip(self):
        self.open_models(*mixed()[:2])
        for i in (0, 1):
            self.sdo(i, 0x6060, "b", 6)
        for word in (6, 7, 15):
            self.step(word, word)
        for _ in range(50):
            self.step(31, 31)
        self.step(15, 15)  # release B4 and consume previous feedback
        targets = (1000, -2_000_000)
        for i, target in enumerate(targets):
            self.assertEqual(self.sdo(i, 0x6041, "H"), 0x9427)
            self.sdo(i, 0x6060, "b", 1)
            self.sdo(i, 0x607A, "i", target)
        self.step(15, 15)
        for row in self.step(63, 63):
            self.assertEqual(row[0] & 0x1000, 0x1000)
        for _ in range(120):
            self.step(15, 15)
        for i, position in enumerate((.001, math.radians(-2))):
            self.assertAlmostEqual(self.sim.rows[i][2], position)
            self.assertEqual(self.sdo(i, 0x6041, "H") & 0x1400, 0x400)
            self.assertEqual(self.sdo(i, 0x6064, "i"), targets[i])
            self.assertEqual(self.sdo(i, 0x606C, "i"), 0)

    def test_copley_fault_does_not_affect_other_axis(self):
        _, rotary, copley, *_ = mixed()
        self.open_models(replace(copley, name="x"), rotary)
        for i in (0, 1):
            self.sdo(i, 0x6060, "b", 1)
        for word in (6, 7, 15):
            self.step(word, word)
        self.sdo(0, 0x6060, "b", -3)
        self.assertTrue(self.step(15, 15)[0][0] & 8)
        self.sdo(0, 0x6060, "b", 1)
        self.assertTrue(self.step(15, 15)[0][0] & 8)
        for i in range(100):
            x, r = self.step(128 if i == 0 else 0, 15)
            self.assertEqual(self.link.r.latest.rows[0][0], 128 if i < 50 else 0)
            self.assertEqual(x[0] & 0x6f, 0x40)
            self.assertEqual(r[0] & 0x6f, 0x27)
        for word, state in ((6, 0x21), (7, 0x23), (15, 0x27)):
            self.assertEqual(self.step(word, 15)[0][0] & 0x6f, state)
