"""Real IPv4 UDP. Local ephemeral ports only, no device or raw-socket access."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

from .support import Client, Runtime, MIXED, Command, Result, Status, rows


class SocketTests(unittest.TestCase):
    def test_separate_deployments_no_sibling_or_model_dependency(self):
        root = Path(__file__).resolve().parents[2] / "src"
        for host, module in (("device_profile_runtime", "client"),
                             ("fmu_runtime_emulator", "runtime")):
            with tempfile.TemporaryDirectory() as tmp:
                shutil.copytree(root / host / "communication", Path(tmp) / "communication",
                                ignore=shutil.ignore_patterns("__pycache__"))
                subprocess.run([sys.executable, "-IS", "-c",
                                "import sys; sys.path.insert(0,'.'); "
                                f"import communication.{module}"],
                               cwd=tmp, check=True, timeout=5)

    def setUp(self):
        self.c = Client(MIXED, retry_ms=60, limit=128)
        self.r = Runtime(MIXED, 123, limit=128)
        self.addCleanup(self.c.close)
        self.addCleanup(self.r.close)

    def wait_for(self, ok, pump=None):
        end = time.monotonic() + 3
        while not ok():
            if time.monotonic() >= end:
                self.fail((self.c.state, self.c.fault, self.r.fault,
                           self.c.stats, self.r.stats))
            if pump:
                pump()
            time.sleep(.002)

    def open_and_initialize(self):
        c, r = self.c, self.r
        remote = r.open()
        c.open()
        c.connect(remote)
        self.wait_for(lambda: c.state == "READY")
        self.assertTrue(r.publish(r.session, rows(MIXED, True), 0, 0))
        self.wait_for(lambda: c.state == "ACTIVE", r.cycle)
        c.cycle(rows(MIXED))
        self.wait_for(lambda: r.last_seq > 0)
        c.request(Command.BENCHMARK, steps=300)
        self.wait_for(lambda: r.job is not None)
        self.assertTrue(r.finish(r.job, elapsed_us=60000))
        self.wait_for(lambda: c.reply and c.reply.result == Result.COMPLETED)
        c.request(Command.INITIALIZE)
        self.wait_for(lambda: r.job is not None)
        r.finish(r.job, initial_rows=rows(MIXED, True))
        self.wait_for(lambda: c.prepared, r.cycle)
        c.request(Command.START)
        self.wait_for(lambda: c.clock_enabled, r.cycle)

    def test_loopback_fragments_two_rates_and_shutdown(self):
        c, r = self.c, self.r
        self.open_and_initialize()
        for step in range(4, 81, 4):
            c.cycle(rows(MIXED, value=step), step)
            self.wait_for(lambda: r.latest and r.latest.step == step)
            # Host may publish at a different rate than incoming targets.
            if step % 8 == 0:
                self.assertTrue(r.publish(r.session, rows(MIXED, True, step),
                                          step, step * 10))
                self.wait_for(lambda: c.latest.step == step, r.cycle)
                self.assertEqual(c.latest.rows, rows(MIXED, True, step))
        r.fail(r.session, 1234)
        self.wait_for(lambda: c.latest.status == Status.FAULT, r.cycle)
        self.assertEqual(c.latest.step, 80)
        self.assertFalse(c.clock_enabled)
        for endpoint in (c, r):
            thread = endpoint.thread
            endpoint.close()
            self.assertFalse(thread.is_alive())

    def test_one_way_outage_across_real_sockets(self):
        c, r = self.c, self.r
        self.open_and_initialize()
        sid = c.session
        # Stop publishing outputs, keep delivering inputs.
        self.wait_for(lambda: c.stats["faults"] > 0, lambda: c.cycle(rows(MIXED)))
        self.assertFalse(c.clock_enabled)
        self.wait_for(lambda: r.stats["faults"] > 0)
        self.wait_for(lambda: c.state == "READY" and c.session != sid)
        self.assertEqual(r.session, c.session)
        self.assertTrue(r.publish(r.session, rows(MIXED, True), 0, 0))
        self.wait_for(lambda: c.state == "ACTIVE", r.cycle)
        self.assertFalse(c.clock_enabled)
        self.assertIsNone(r.latest)
        self.assertTrue(r.thread.is_alive() and c.thread.is_alive())
