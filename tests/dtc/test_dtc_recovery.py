"""Deterministic clock, actual DTC OD and two independent UDP codecs."""
from pathlib import Path
import tempfile
import unittest

from device_profile_runtime.communication import Command, Status
from device_profile_runtime.configuration import load
from device_profile_runtime.devices import ProfileStore
from device_profile_runtime.runtime import Runtime
from device_profile_runtime.simulation_time.benchmark import Measurement
from device_profile_runtime.simulation_time.storage import BenchmarkStore
from tests.m3.support import Link, DEMO
from .test_dtc_devices import EXAMPLE


def image(position=0., sw=0x40):
    return ((sw, 1, position, 0.), (0x40, 1, .001, 0.),
            (0x40, 1, .002, 0.), (1, 0), (0, 1))


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        cfg = load(EXAMPLE)
        store = self.enterContext(ProfileStore(root))
        BenchmarkStore(root, cfg).save(Measurement(1000, 300000))
        self.p = p = Link(DEMO)
        p.join()
        self.rt = Runtime(cfg, store, client=p.c, clock_ns=lambda: p.now*1000000)
        self.addCleanup(self.rt.close)
        self.rec = self.rt.recovery
        self.x, self.y, self.z = self.rt.drives
        self.cycle()
        self.finish(.006)
        for _ in range(5):
            self.cycle()
        self.assertEqual(self.rt.time.phase, 'running')
        self.assertFalse(self.rt.blocked)

    def finish(self, pos=0.):
        p = self.p
        self.assertEqual(p.r.job.command, Command.INITIALIZE)
        self.assertTrue(p.r.finish(p.r.job, initial_rows=image(pos)))
        p.to_c()
        self.cycle()

    def cycle(self):
        self.p.advance(2)
        self.rt._exchange()
        self.p.to_r()
        self.p.r.cycle()
        self.p.to_c()

    def fault(self):
        self.p.r.fail(self.p.r.session, 3)
        self.p.to_c()
        self.cycle()
        self.assertTrue(self.rt.model_fault)
        self.assertEqual(self.rec.state, 'blocked')

    def replace(self):
        self.fault()
        self.rec.execute()
        self.p.to_r()
        self.p.r.simulation_id += 1
        self.finish()
        self.assertEqual(self.rec.state, 'positions')
        return self.rec.ticket

    def test_per_axis_acceptance_and_inhibited_reset(self):
        ticket = self.replace()
        axes = self.rec.status()['axes']
        self.assertEqual((axes[self.x]['before'], axes[self.x]['proposed']), (6000, 0))
        self.assertEqual(axes[self.x]['position'], 6000)
        with self.assertRaises(ValueError):
            self.rec.accept(self.x, 'old')
        self.rec.accept(self.x, ticket)
        for _ in range(3):
            self.cycle()
        self.assertFalse(self.rt.blocked)
        self.assertTrue(self.p.c.clock_enabled)
        self.assertEqual(self.rt.time.clock.applied, 100)
        self.assertTrue(self.rt.drives[self.x].reset_required)
        drive = self.rt.drives[self.y]
        drive.active = True
        drive.with_fault_reset((0,), 1, 0)
        self.assertEqual(drive.with_fault_reset((0x8f,), 2, 0)[0] & 0x88, 0)
        for name in (self.y, self.z):
            self.rec.accept(name, ticket)
            self.assertFalse(self.rt.drives[name].position_pending)
        self.assertIsNone(self.rec.ticket)
        with self.assertRaises(ValueError):
            self.rec.accept(self.x, ticket)

    def test_disconnect_invalidates_approval(self):
        old = self.replace()
        self.p.advance(510)
        self.cycle()
        self.assertIsNone(self.rec.ticket)
        with self.assertRaises(ValueError):
            self.rec.accept(self.x, old)
        self.assertTrue(self.rt.blocked)
        self.assertFalse(self.p.c.clock_enabled)

    def test_initialize_completion_ahead_of_fresh_image(self):
        self.fault()
        self.rec.execute()
        p = self.p
        p.to_r()
        p.r.simulation_id += 1
        p.r.finish(p.r.take_job(), initial_rows=image())
        new_image = p.down.pop()
        p.to_c()
        self.assertTrue(p.c.awaiting_feedback)
        self.assertEqual(p.c.latest.status, Status.FAULT)
        self.rt._exchange()
        self.assertEqual(self.rec.state, 'initializing')
        p.down.append(new_image)
        p.to_c()
        self.cycle()
        self.assertEqual(self.rec.state, 'positions')

    def test_failure_before_first_measurement(self):
        t, p = self.rt.time, self.p
        t.measurement = t.cached = t.generation = None
        t.available = 0
        self.fault()
        self.rec.execute()
        p.to_r()
        p.r.simulation_id += 1
        self.finish()
        self.assertEqual(p.r.job.command, Command.BENCHMARK)
        p.r.finish(p.r.take_job(), elapsed_us=280000)
        p.to_c()
        self.cycle()
        p.r.simulation_id += 1
        self.finish()
        t.save.result(timeout=1)
        self.cycle()
        self.assertEqual(self.rec.state, 'positions')
        self.assertEqual(t.available, 500)
        self.assertFalse(p.c.clock_enabled)

    def test_same_id_is_not_enough_after_failed_step(self):
        self.fault()
        self.rec.execute()
        self.p.to_r()
        self.finish()  # bad peer reuses the failed ID
        self.assertTrue(self.rt.blocked)
        self.assertEqual(self.rec.state, 'blocked')
        self.assertIsNone(self.rec.ticket)
        self.assertFalse(self.p.c.clock_enabled)

    def test_single_drive_fault_does_not_stop_other_devices(self):
        r = self.p.r
        for step, sw in ((1,8), (2,0x40)):
            self.assertTrue(r.publish(r.session, image(.003, sw), step, step*10))
            r.cycle()
            self.p.to_c()
            self.cycle()
            self.assertEqual(bool(self.rt.drives[self.x].drive_fault), bool(sw & 8))
            self.assertIsNone(self.rt.drives[self.y].drive_fault)
            self.assertFalse(self.rt.blocked)
            self.assertEqual(self.rt.time.phase, 'running')

    def test_no_execution_before_start_confirmation(self):
        ticket = self.replace()
        self.rec.accept(self.x, ticket)
        p = self.p
        p.to_r()
        response = p.down[-2]
        p.down.clear()
        p.r.cycle()
        p.to_c()
        self.cycle()
        self.assertTrue(self.rt.blocked)
        self.assertEqual(p.c.latest.status, Status.RUNNING)
        self.assertFalse(p.c.clock_enabled)
        p.down.append(response)
        p.to_c()
        self.cycle()
        self.assertFalse(self.rt.blocked)
        self.assertEqual(self.rt.time.clock.target, 0)
