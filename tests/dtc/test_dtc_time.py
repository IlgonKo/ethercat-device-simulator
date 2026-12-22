"""RF-031 control flow over the actual RF-026 datagram codecs."""
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from device_profile_runtime.communication import Command
from device_profile_runtime.configuration import load
from device_profile_runtime.simulation_time.benchmark import Measurement
from device_profile_runtime.simulation_time.manager import TimeManager, State
from device_profile_runtime.simulation_time.storage import BenchmarkStore, consume_request
from device_profile_runtime.simulation_time import time_gear_od as od
from .test_dtc_devices import EXAMPLE
from tests.m3.support import Link, rows


class TimeControl(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.cfg = load(EXAMPLE)
        self.store = BenchmarkStore(self.root, self.cfg)

    def connect(self, manual=False):
        self.link = link = Link(self.cfg.interfaces)
        link.join()
        self.manager = m = TimeManager(self.store, manual)
        self.addCleanup(m.close)
        self.cycle()
        return m

    def cycle(self, ms=2):
        link, m = self.link, self.manager
        link.advance(ms)
        now = link.now * 1000000
        step = m.update(link.c, now)
        link.exchange(step)
        m.sent(now, step)
        return step

    def bench(self, elapsed=433084):
        r = self.link.r
        self.assertEqual((r.job.command, r.job.steps), (Command.BENCHMARK, 1000))
        self.assertTrue(r.finish(r.job, elapsed_us=elapsed))
        self.link.to_c()
        self.cycle()

    def ready(self):
        link, m = self.link, self.manager
        self.assertEqual(link.r.job.command, Command.INITIALIZE)
        link.r.finish(link.r.job, initial_rows=rows(link.models, True))
        link.to_c()
        self.cycle()
        if m.save:
            m.save.result(timeout=1)
        self.cycle()
        self.assertEqual(m.state, State.READY)

    def start(self):
        self.cycle()
        self.assertTrue(self.link.c.clock_enabled)
        self.assertEqual(self.cycle(120), 0)
        self.assertEqual(self.manager.state, State.APPLYING)
        self.assertEqual(self.cycle(), 1)
        self.complete(1)
        self.assertEqual(self.manager.state, State.RUNNING)

    def complete(self, step):
        r = self.link.r
        r.publish(r.session, rows(self.link.models, True), step, step*10)
        r.cycle()
        self.link.to_c()
        self.cycle(0)

    def write(self, value, sub=1, width=4):
        return od.dispatch(self.manager, dict(op='write', subindex=sub,
                                             data=value.to_bytes(width,'little').hex()))

    def test_auto_application_feedback_and_restart(self):
        m = self.connect()
        self.assertEqual(m.state, State.BENCHMARKING)
        self.assertIn('error', self.write(100))
        self.bench()
        self.assertIsNone(self.store.load())
        self.ready()
        self.start()
        self.assertEqual(m.available, 320)
        for bad in (0, 15, 330):
            self.assertIn('error', self.write(bad))
        self.assertIn('error', self.write(30, width=2))
        for sub in (0, 2, 3, 4, 5, 6):
            self.assertIn('error', self.write(10, sub))
        self.assertEqual(m.requested, 100)
        self.assertEqual(self.write(50), {})
        self.assertEqual((m.requested, m.clock.applied), (50, 100))
        self.assertEqual(self.cycle(), 1)
        self.assertIsNone(m.confirm_step)
        self.assertEqual(self.cycle(), 2)
        self.assertEqual(self.write(50), {})
        self.cycle()
        self.assertEqual((m.state, m.confirm_step), (State.APPLYING, 2))
        self.complete(2)
        self.assertEqual(m.state, State.RUNNING)
        self.assertEqual(self.write(50), {})
        self.assertEqual(m.state, State.RUNNING)
        m = self.connect()
        self.ready()
        self.assertEqual((m.requested, m.available, m.clock.target), (100, 320, 0))
        self.start()

    def test_limits_and_measurement_rejection(self):
        for steps, elapsed in ((999, 1), (1001, 2), (1000, 0), (1000, -1)):
            with self.assertRaises(ValueError):
                Measurement(steps, elapsed)
        for us, expected in ((1400000,100), (1400001,90), (14000000,10), (14000001,0)):
            self.store.save(Measurement(1000, us))
            m = self.connect()
            self.ready()
            self.assertEqual(m.available, expected)
            if expected < 100:
                self.cycle(200)
                self.assertEqual(m.state, State.READY)
                self.assertFalse(self.link.c.clock_enabled)
                self.assertIn('error', self.write(100))
                if not expected:
                    self.assertIn('error', self.write(10))
                    continue
                self.assertEqual(self.write(expected), {})
            self.cycle()
            self.assertTrue(self.link.c.clock_enabled)

    def test_manual_once_and_config_identity(self):
        self.assertTrue(consume_request(self.root, 'a'))
        self.assertFalse(consume_request(self.root, 'a'))
        self.assertTrue(consume_request(self.root, 'b'))
        self.assertFalse(consume_request(self.root, ''))
        for elapsed in (400000, 300000):
            m = self.connect(True)
            self.bench(elapsed)
            self.ready()
            self.cycle(200)
            self.assertFalse(self.link.c.clock_enabled)
            self.assertEqual(m.clock.target, 0)
            self.assertEqual(self.store.load().elapsed_us, elapsed)
        self.assertIsNone(BenchmarkStore(self.root, replace(self.cfg, backend='omniverse')).load())
        self.assertIsNotNone(BenchmarkStore(self.root, replace(self.cfg, peer=('localhost',42))).load())
        self.cfg = replace(self.cfg, devices=tuple([dict(self.cfg.devices[0], mode='rotary'),
                                                   *self.cfg.devices[1:]]))
        self.store = BenchmarkStore(self.root, self.cfg)
        self.assertIsNone(self.store.load())
        self.connect()
        self.bench()
        self.ready()
        self.connect()
        self.ready()

    def test_failed_remeasurement_preserves_last_success(self):
        old = Measurement(1000, 400000)
        self.store.save(old)
        m = self.connect(True)
        self.bench()
        self.link.r.fail(self.link.r.session, 19)
        self.link.to_c()
        self.cycle()
        self.assertEqual(m.failure, 'EXTERNAL_FAULT_19')
        self.assertEqual(self.store.load(), old)
        with patch('os.replace', side_effect=OSError('disk full')):
            with self.assertRaises(OSError):
                self.store.save(Measurement(1000, 300000))
        self.assertEqual(self.store.load(), old)

    def test_nonzero_initial_counter_and_model_replacement(self):
        old = Measurement(1000, 400000)
        self.store.save(old)
        for field in ('step', 'execution_us'):
            m = self.connect(True)
            self.bench()
            link = self.link
            link.r.finish(link.r.job, initial_rows=rows(link.models, True))
            link.to_c()
            link.c.latest = replace(link.c.latest, **{field: 1})
            self.cycle()
            self.assertEqual(m.failure, 'INVALID_INITIAL_IMAGE')
            self.assertEqual(self.store.load(), old)
        m = self.connect()
        self.ready()
        self.start()
        self.link.r.simulation_id += 1
        self.link.r.cycle()
        self.link.to_c()
        self.cycle()
        self.assertEqual(m.failure, 'SIMULATION_CHANGED')
        self.assertEqual(self.store.load(), old)

    def test_measurement_deferred_until_confirmation_after_loss(self):
        m = self.connect()
        link = self.link
        self.assertTrue(link.r.finish(link.r.job, elapsed_us=450000))
        link.down.clear()  # Lose the completion. Retried transaction must be idempotent.
        self.cycle(255)
        self.assertIsNone(link.r.job)
        self.cycle()
        self.assertEqual(link.r.job.command, Command.INITIALIZE)
        self.ready()
        self.start()
        self.assertEqual(m.available, 310)

    def test_stalled_steps_despite_working_watchdog(self):
        m = self.connect()
        self.bench()
        self.ready()
        self.start()
        for _ in range(12):
            self.cycle(100)
        self.assertEqual(self.link.c.state, 'ACTIVE')
        self.assertEqual(m.failure, 'MODEL_EXECUTION_LAG')
        self.assertIn('error', self.write(100))
        frozen = m.clock.target
        self.complete(frozen)
        self.assertEqual(self.cycle(100), frozen)
        self.assertEqual(m.state, State.FAULT)
