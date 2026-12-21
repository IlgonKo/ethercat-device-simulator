"""End-to-end RF-027 tests with real sockets, native FMUs and the DTC peer."""
import os
import subprocess
import sys
import threading
import time
import unittest

from device_profile_runtime.communication.client import Client
from device_profile_runtime.communication.wire import Command, Result, Status, MEASUREMENT
from fmu_runtime_emulator.configuration import ROOT
from fmu_runtime_emulator.host import Failure, Host
from fmu_runtime_emulator.wrappers.drive import pp
from .test_emulator_models import mixed, native


@native
class UdpTest(unittest.TestCase):
    def start_host(self, **options):
        self.host = Host(mixed(), **options)
        self.addCleanup(self.host.close)
        self.addr = self.host.open()
        self.thread = threading.Thread(target=self.host.serve)
        self.thread.start()
        self.addCleanup(self.thread.join, 3)
        self.addCleanup(self.host.stop.set)

    def connect(self, names=("x",)):
        table = {s.name: s.interface for s in mixed()}
        self.c = Client([(k, table[k]) for k in names])
        self.addCleanup(self.c.close)
        self.c.open()
        self.c.connect(self.addr)
        self.target = 0
        defaults = {1: pp(0), 257: (0, 0), 513: (0,)}
        self.rows = tuple(defaults[table[name]] for name in names)
        self.wait(lambda: self.c.state == "ACTIVE")

    def wait(self, condition, timeout=5):
        limit = time.monotonic() + timeout
        while not condition():
            self.c.cycle(self.rows, self.target)
            self.assertNotEqual(self.c.state, "FAULT", self.c.fault)
            if time.monotonic() > limit:
                self.fail(f"UDP timeout: {self.c.reply}, {self.c.latest}")
            time.sleep(.002)

    def start(self):
        self.c.request(Command.INITIALIZE)
        self.wait(lambda: self.c.prepared)
        self.assertEqual((self.c.latest.step, self.c.latest.execution_us), (0, 0))
        self.c.request(Command.START)
        self.wait(lambda: self.c.clock_enabled)

    def run_to(self, step, *rows):
        self.target = step
        self.rows = rows
        self.wait(lambda: self.c.latest.step == step)
        return self.c.latest.rows

    def test_mixed_benchmark_heartbeat_initialize_and_run(self):
        self.start_host()
        self.connect(("delay", "loader", "c", "r", "x"))
        c = self.c
        first = c.latest
        self.rows = ((123,), (1, 0), pp(6), pp(6), pp(6))
        c.request(Command.BENCHMARK, steps=700)
        self.wait(lambda: c.latest.status == Status.BENCHMARKING)
        self.assertEqual(c.latest.rows, first.rows)
        self.wait(lambda: c.reply and c.reply.result == Result.COMPLETED)
        count, micros = MEASUREMENT.unpack(c.reply.data)
        self.assertEqual(count, 700)
        self.assertGreater(micros, 0)
        self.assertEqual(c.latest.rows, first.rows)
        self.start()
        self.assertNotEqual(first.simulation_id, c.latest.simulation_id)
        self.assertEqual(first.rows, c.latest.rows)
        self.assertEqual(c.latest.step, 0)
        out = self.run_to(8, *self.rows)
        self.assertEqual(out[0], (123,))
        self.assertEqual([o[0] & 0x6f for o in out[2:]], [33, 33, 33])
        self.assertEqual(c.stats["faults"], 0)
        self.assertEqual(c.stats["invalid"], 0)
        self.assertEqual(self.host.link.stats["invalid"], 0)

    def test_three_drives_reordered_pp(self):
        self.start_host()
        self.connect(("r", "c", "x"))
        self.start()
        for i, cw in enumerate((6, 7, 15), 1):
            self.run_to(i, *([pp(cw)] * 3))
        for tick, cw in ((4, 15), (54, 31), (55, 15)):
            home = pp(cw)._replace(mode_request=6)
            rotary, copley, linear = self.run_to(tick, home, pp(15), home)
            for row in (rotary, linear):
                self.assertEqual((row[1], row[0] & 0x3400), (6, 0x1400 if cw == 31 else 0x400))
            self.assertEqual(copley[1], 1)
        self.run_to(56, pp(15), pp(15), pp(15))
        targets = (.003, -.001, .002)
        ack = self.run_to(57, *(pp(63, p) for p in targets))
        self.assertTrue(all(row[0] & 0x1000 for row in ack))
        results = self.run_to(165, *(pp(15, p) for p in targets))
        for row, target in zip(results, targets):
            self.assertTrue(row[0] & 0x400)
            self.assertAlmostEqual(row[2], target)
            self.assertEqual(row[3], 0)

    def test_absolute_pp_over_udp_and_retained_feedback_after_timeout(self):
        self.start_host(watchdog_ms=150)
        self.connect()
        first = self.c.latest
        self.start()
        self.assertEqual(self.c.latest.simulation_id, first.simulation_id)
        for i, cw in enumerate((6, 7, 15), 1):
            self.run_to(i, pp(cw))
        self.run_to(4, pp(15)._replace(mode_request=6))
        home, = self.run_to(54, pp(31)._replace(mode_request=6))
        self.assertEqual((home[1], home[0] & 0x3400), (6, 0x1400))
        self.assertTrue(home[0] & 0x8000)  # reference validity is separate
        release, = self.run_to(55, pp(15)._replace(mode_request=6))
        self.assertEqual((release[1], release[0] & 0x3400), (6, 0x400))
        self.run_to(56, pp(15))
        ack, = self.run_to(57, pp(63, .002))
        self.assertTrue(ack[0] & 0x1000)
        reached, = self.run_to(120, pp(15, .002))
        self.assertTrue(reached[0] & 0x400)
        self.assertAlmostEqual(reached[2], .002)
        self.assertEqual(reached[3], 0)
        self.run_to(121, pp(63, 0))
        moving, = self.run_to(133, pp(15, 0))
        self.assertTrue(0 < moving[2] < .002)
        self.c.close()
        time.sleep(.25)
        self.assertEqual(self.host.link.fault, "WATCHDOG")
        self.connect()
        self.assertEqual(self.c.latest.simulation_id, first.simulation_id)
        self.assertEqual(self.c.latest.step, 133)
        for _ in range(10):
            self.c.cycle((pp(63, .002),), 300)
            time.sleep(.004)
        self.assertEqual(self.c.latest.rows, (moving,))
        self.assertFalse(self.c.clock_enabled)
        self.assertEqual(self.host.sim.step, 133)

    def test_slow_step_then_failure_keeps_wd_and_last_output(self):
        self.start_host(watchdog_ms=150)
        self.connect(("delay", "x"))
        self.start()
        self.run_to(1, (1,), pp(6))
        before = self.c.latest
        gate = threading.Event()
        def delayed_fault(row):
            gate.set()
            time.sleep(.65)
            raise RuntimeError("injected model error")
        self.host.sim.models["x"].advance = delayed_fault
        self.target = 5
        self.wait(gate.is_set)
        self.wait(lambda: self.c.latest.wd != before.wd)
        with self.assertLogs("fmu_runtime_emulator.host", "ERROR"):
            self.wait(lambda: self.c.latest.status == Status.FAULT)
        self.assertEqual(self.c.latest.error, Failure.STEP)
        self.assertEqual(self.c.latest.rows, before.rows)
        self.assertEqual(self.c.latest.step, 1)
        self.assertEqual(self.c.stats["faults"], 0)
        self.assertFalse(self.c.clock_enabled)

    def test_watchdog_during_step_drops_stale_result(self):
        self.start_host(watchdog_ms=120)
        self.connect(("delay",))
        self.start()
        self.run_to(7, (123,))
        model = self.host.sim.models["delay"]
        original = model.advance
        entered, release = threading.Event(), threading.Event()
        self.addCleanup(release.set)

        def delayed(row):
            entered.set()
            release.wait(3)
            return original(row)

        model.advance = delayed
        self.target = 8
        self.wait(entered.is_set)
        self.c.close()
        time.sleep(.23)
        self.assertEqual(self.host.link.fault, "WATCHDOG")
        release.set()
        self.connect(("delay",))
        self.assertTrue(self.host.sim.interrupted)
        self.assertEqual(self.c.latest.step, 7)
        self.assertEqual(self.c.latest.rows, ((0,),))
        self.start()
        self.assertFalse(self.host.sim.interrupted)
        self.assertEqual(self.run_to(8, (9,)), ((9,),))

    def test_watchdog_cancels_benchmark_and_discards_trial(self):
        self.start_host(watchdog_ms=130)
        self.connect(("x",))
        first = self.c.latest
        self.c.request(Command.BENCHMARK, steps=1000000)
        self.wait(lambda: self.c.latest.status == Status.BENCHMARKING)
        self.c.close()
        time.sleep(.25)
        self.assertEqual(self.host.link.fault, "WATCHDOG")
        self.connect(("x",))
        self.assertNotEqual(self.c.latest.simulation_id, first.simulation_id)
        self.assertEqual(self.c.latest.rows, first.rows)
        self.assertEqual(self.c.latest.step, 0)
        self.assertIsNone(self.c.reply)
        self.start()

    def test_failed_initialization_inhibits_start(self):
        self.start_host()
        self.connect()
        def failed():
            raise RuntimeError("injected initialization failure")
        self.host.sim.initialize = failed
        with self.assertLogs("fmu_runtime_emulator.host", "ERROR"):
            self.c.request(Command.INITIALIZE)
            self.wait(lambda: self.c.latest.status == Status.FAULT)
        self.assertEqual(self.c.reply.result, Result.FAILED)
        self.assertEqual(self.c.latest.error, Failure.INITIALIZE)
        with self.assertRaises(RuntimeError):
            self.c.request(Command.START)

    def test_standalone_demo_process(self):
        env = dict(os.environ, EMULATOR_PORT="0", EMULATOR_HOST="127.0.0.1",
                   EMULATOR_MODELS=str(ROOT / "emulator/models.json"), PYTHONPATH=str(ROOT / "src"))
        child = subprocess.Popen([sys.executable, "-m", "fmu_runtime_emulator"],
                                 stdout=subprocess.PIPE, text=True, cwd=ROOT, env=env)
        try:
            line = child.stdout.readline()
            self.assertIn("ready on", line)
            self.addr = ("127.0.0.1", int(line.split(":")[1].split()[0]))
            names = ("virtual-axis-0", "virtual-axis-1", "virtual-axis-2", "loader1", "loader2")
            self.c = Client(list(zip(names, (1, 1, 1, 257, 257))))
            self.addCleanup(self.c.close)
            self.c.open()
            self.c.connect(self.addr)
            self.rows = (pp(6), pp(0), pp(0), (1, 0), (0, 1))
            self.target = 0
            self.wait(lambda: self.c.state == "ACTIVE")
            self.start()
            start = time.monotonic()
            for tick in range(1, 126):
                self.target = tick * 4
                self.c.cycle(self.rows, self.target)
                time.sleep(max(0., start + tick * .008 - time.monotonic()))
            self.wait(lambda: self.c.latest.step == 500)
            self.assertEqual(self.c.latest.rows[-2:], ((1, 0), (0, 1)))
            self.assertEqual([v[0] for v in self.c.latest.rows[:3]], [33, 64, 64])
            self.assertEqual(self.c.stats["faults"], 0)
        finally:
            child.terminate()
            child.stdout.close()
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        self.assertEqual(child.returncode, 0)
