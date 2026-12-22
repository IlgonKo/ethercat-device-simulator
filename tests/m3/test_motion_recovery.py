"""Real FMUs. No hidden doStep across cancellation or wall-clock gaps."""
import unittest

from fmu_runtime_emulator.simulation_runtime import Simulation
from fmu_runtime_emulator.wrappers.drive import pp
from .test_emulator_models import mixed, native


@native
class MotionInterlock(unittest.TestCase):
    def setUp(self):
        self.sim = self.enterContext(Simulation(mixed()[:3]))

    def drive(self, word, n=1, target=.04, mode=1, speed=0):
        row = pp(word, target)._replace(mode_request=mode, target_velocity=speed)
        for _ in range(n):
            self.sim.advance(self.sim.step+1, (row, row, pp(word, target)))
        return self.sim.rows

    def enable(self):
        for cw, state in ((6, 33), (7, 35), (15, 39)):
            self.assertEqual([r[0] & 0x6f for r in self.drive(cw)], [state]*3)

    def start_motion(self):
        self.enable()
        self.drive(15, mode=6)
        self.drive(31, 52, mode=6)
        self.drive(15, mode=6)
        self.drive(15)
        self.drive(63)
        rows = self.drive(15, 25)
        self.assertTrue(all(0 < row[2] < .04 and row[3] > 0 for row in rows), rows)
        return tuple(row[2] for row in rows)

    def test_arm_disable_preserve_position_and_require_fresh_move(self):
        pos = self.start_motion()
        step, generation = self.sim.step, self.sim.simulation_id
        self.sim.cancel_motion()
        self.assertEqual((self.sim.step, self.sim.simulation_id), (step,generation))
        for word in (128,128,63,15,6,7,15,63):
            rows = self.drive(word, 4)
            self.assertEqual(tuple(r[2] for r in rows), pos)
            self.assertTrue(all(r[0] & 0x146f == 8 and r[3] == 0 for r in rows), rows)
        # Another interruption while the first reset is still outstanding.
        self.sim.cancel_motion()
        self.drive(0, 2)
        self.drive(128)
        self.drive(0)
        self.drive(15, 2)
        self.drive(6)
        self.drive(7)
        rows = self.drive(63, 4)
        self.assertTrue(all(row[0]&0x6f != 39 for row in rows))
        rows = self.drive(15, 15)
        self.assertEqual(tuple(r[2] for r in rows), pos)
        self.assertTrue(all(row[0]&0x6f == 39 for row in rows), rows)
        self.drive(63)  # fresh edge at the same absolute target
        rows = self.drive(15, 5)
        self.assertTrue(all(r[3] > 0 for r in rows), rows)

    def test_stale_pv_and_jog_cannot_enable(self):
        for mode,word,speed in ((3,15,.03),(-3,31,0)):
            self.sim.cancel_motion()
            self.drive(0)
            self.drive(128)
            self.drive(6)
            self.drive(7)
            for r in self.drive(word, 5, mode=mode, speed=speed)[:2]:
                self.assertEqual((r[0]&0x6f, r[3]), (35,0))
