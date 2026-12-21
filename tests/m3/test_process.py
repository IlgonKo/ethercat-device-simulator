"""Bench the real UDP path with an isolated, deliberately slower mock host."""
import json
from pathlib import Path
import subprocess
import sys
import time
import unittest

if __name__ != "__main__":
    from .support import Client, DEMO, Command, Result, rows


def external_host():
    # The child has no DTC, EtherCAT or FMI packages on its import path.
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] /
                           "src/fmu_runtime_emulator"))
    from communication import Runtime, DRIVE, CYLINDER, Command, Status
    models = [(f"virtual-axis-{i}", DRIVE) for i in range(3)]
    models.extend([("loader1", CYLINDER), ("loader2", CYLINDER)])
    r = Runtime(models, 12345)
    print(r.open()[1], flush=True)
    startup = ((0x40, 1, 0., 0.),) * 3 + ((0, 1), (0, 1))
    try:
        deadline = time.monotonic() + 12
        while time.monotonic() < deadline:
            if not r.session:
                time.sleep(.002)
                continue
            r.publish(r.session, startup, 0, 0)
            break
        while time.monotonic() < deadline and r.session:
            job, image = r.take_job(), r.latest
            if job and job.command == Command.INITIALIZE:
                r.finish(job, initial_rows=startup)
            if image and r.status == Status.RUNNING and image.step > r.step:
                # Echo independent target positions, no simulated drive physics.
                feedback = tuple((0x27, 1, v[3], 0.) for v in image.rows[:3])
                r.publish(image.session, feedback + image.rows[3:],
                          image.step, image.step * 5)
            r.cycle()
            time.sleep(.012)
    finally:
        r.close()


class ProcessTest(unittest.TestCase):
    def test_three_drives_two_loaders(self):
        child = subprocess.Popen([sys.executable, "-IS", __file__],
                                 stdout=subprocess.PIPE, text=True)
        c = Client(DEMO)
        try:
            port = int(child.stdout.readline())
            c.open()
            c.connect(("127.0.0.1", port))
            deadline = time.monotonic() + 5
            phase = 0
            while time.monotonic() < deadline and not c.clock_enabled:
                c.cycle(rows(DEMO))
                if c.state == "ACTIVE" and phase == 0:
                    c.request(Command.INITIALIZE)
                    phase = 1
                elif c.prepared and phase == 1:
                    c.request(Command.START)
                    phase = 2
                time.sleep(.008)
            self.assertTrue(c.clock_enabled)
            self.assertEqual(c.reply.result, Result.COMPLETED)
            seen = set()
            t0 = time.monotonic()
            for tick in range(1, 301):
                signals = tuple((15, 1, 0, tick + axis, *([0.] * 13))
                                for axis in range(3))
                image = c.cycle(signals + ((1, 0), (0, 1)), tick * 4)
                self.assertTrue(c.clock_enabled)
                self.assertEqual(image.simulation_id, 12345)
                self.assertLessEqual(image.step, tick * 4)
                if image.step:
                    seen.add(image.step)
                    self.assertEqual([s[2] for s in image.rows[:3]],
                                     [image.step // 4 + i for i in range(3)])
                    self.assertEqual(image.rows[3:], ((1, 0), (0, 1)))
                time.sleep(max(0., t0 + tick * .008 - time.monotonic()))
            deadline = time.monotonic() + .4
            while time.monotonic() < deadline and c.latest.step < 1200:
                time.sleep(.002)
            self.assertEqual(c.latest.step, 1200)
            self.assertGreater(len(seen), 1)
            self.assertEqual(c.stats["faults"], 0)
            self.assertEqual(c.stats["invalid"], 0)
            print("RF026_LOOPBACK", json.dumps(dict(cycles=300, final_step=c.latest.step,
                  distinct_feedback=len(seen), faults=c.stats["faults"])))
        finally:
            c.close()
            child.stdout.close()
            try:
                child.wait(timeout=1)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
        self.assertEqual(child.returncode, 0)


if __name__ == "__main__":
    external_host()
