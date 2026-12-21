"""Native Linux FMI checks. Keep packet-only tests usable on hosts without FMPy."""
from dataclasses import replace
from importlib.util import find_spec
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from fmu_runtime_emulator.configuration import ROOT, DRIVES, IO, load_instances
from fmu_runtime_emulator.wrappers import create
from fmu_runtime_emulator.wrappers.drive import pp

ARTIFACTS = set(DRIVES.values()) | {v[1] for v in IO.values()}
native = unittest.skipUnless(find_spec("fmpy") and all(
    (ROOT / "model_artifacts" / name).is_file() for name in ARTIFACTS),
    "requires FMPy and five Linux FMUs")


def mixed():
    return load_instances(ROOT / "emulator/mixed.json")


@native
class ModelTest(unittest.TestCase):
    def model(self, spec):
        m = create(spec)
        self.addCleanup(m.close)
        return m

    def test_wrong_axis_version_and_units_fail_before_native_loading(self):
        linear, rotary, *_ = mixed()
        for spec, other in ((linear, rotary), (rotary, linear)):
            with self.subTest(axis=spec.mode), TemporaryDirectory() as folder:
                artifact = Path(folder) / spec.artifact.name
                # Description only. No binary should be loaded for invalid ports.
                with ZipFile(spec.artifact) as source, ZipFile(other.artifact) as swapped:
                    xml = source.read("modelDescription.xml")
                    wrong_mode = swapped.read("modelDescription.xml")
                cases = (
                    (wrong_mode, "expected FKrCmmt"),
                    (xml.replace(b"quick_stop_mode", b"quick_stop_option"), "quick_stop_mode"),
                    (xml.replace(b"Int16 name=\"quick_stop_mode", b"Int32 name=\"quick_stop_mode"), "quick_stop_mode"),
                    (xml.replace(b'unit="s"', b'unit="m"' if spec.mode == "linear" else b'unit="rad"', 1),
                     "position_window_time"),
                )
                for bad, reason in cases:
                    self.assertNotEqual(bad, xml)
                    with ZipFile(artifact, "w") as archive:
                        archive.writestr("modelDescription.xml", bad)
                    with self.assertRaisesRegex(ValueError, f"^{spec.name}: .*{reason}"):
                        create(replace(spec, artifact=artifact))

    def test_v2_benchmark_uses_current_homing_bits_and_releases_start(self):
        for spec in mixed()[:2]:
            m = self.model(spec)
            def action(status):
                return m.benchmark(0, (status, 6, 0., 0.))[:2]
            self.assertEqual(action(0x8427), (31, 6))  # referenced only
            self.assertEqual(action(0x1027), (31, 6))  # attained, still moving
            with self.assertRaisesRegex(RuntimeError, "Homing error"):
                action(0x2427)
            self.assertEqual(action(0x1427), (15, 6))  # B15 not required
            self.assertEqual(action(0x0427), (15, 1))

    def test_representative_pp_both_directions(self):
        x, r, c, *_ = mixed()
        for spec in (x, r, c, replace(c, mode="rotary")):
            with self.subTest(model=spec.model, mode=spec.mode):
                m = self.model(spec)
                out = m.output()
                outputs = []
                for i in range(300):
                    out = m.advance(m.benchmark(i, out))
                    outputs.append(out)
                self.assertGreaterEqual(sum(bool(o[0] & 0x1000) for o in outputs), 2)
                # Copley can overshoot while decelerating. Compare actual PP
                # completions, not trajectory extrema or Homing completion.
                reached = [o for o in outputs if o[1] == 1 and o[0] & 0x400]
                self.assertGreaterEqual(len(reached), 2)
                for result, expected in zip(reached[:2], (.002, -.002)):
                    self.assertAlmostEqual(result[2], expected, places=6)
                    self.assertEqual(result[3], 0)
                self.assertAlmostEqual(max(o[3] for o in outputs), .04, places=5)
                self.assertEqual(m.runner.time, .6)

    def test_copley_fault_reset_and_disable(self):
        m = self.model(mixed()[2])
        for cw in (6, 7, 15, 0x3f, 15):
            out = m.advance(pp(cw, .002))
        self.assertTrue(out[0] & 0x8000)
        self.assertGreater(m.advance(pp(0x10f, .002))[2], out[2])
        hold = m.advance(pp(0))[2]
        for cw in (6, 7, 0x1f, 0x1f):
            self.assertEqual(m.advance(pp(cw, .002))[2], hold)
        for invalid in (pp(15)._replace(profile_deceleration=2),
                        pp(15)._replace(mode_request=-3)):
            self.assertTrue(m.advance(invalid)[0] & 8)
            self.assertTrue(m.advance(pp(15))[0] & 8)
            for cw in (0x8f, 15, 6, 7, 15):
                out = m.advance(pp(cw))
            self.assertEqual(out[0] & 0x6f, 0x27)

    def test_copley_rejects_unsupported_modes_on_both_axes(self):
        for mode in ("linear", "rotary"):
            for request in (3, -3, 6, 8):
                with self.subTest(mode=mode, request=request):
                    m = self.model(replace(mixed()[2], mode=mode))
                    for cw in (6, 7, 15):
                        m.advance(pp(cw))
                    status, display, *_ = m.advance(pp(15)._replace(mode_request=request))
                    self.assertEqual(status & 0x8008, 0x8008)
                    self.assertNotEqual(display, request)

    def test_digital_sensors_and_commands(self):
        m = self.model(mixed()[3])
        self.assertEqual(m.output(), (False, True))
        for row in ((0, 0), (1, 1), (1, 0), (0, 1)):
            for _ in range(200):
                out = m.advance(row)
            if sum(row) == 1:
                self.assertEqual(out, row)
            self.assertFalse(all(out))

    def test_delay_exact_sample_and_instance_isolation(self):
        spec = mixed()[4]
        a, b = self.model(spec), self.model(replace(spec, name="other"))
        for value in (-32768, 0, 32767):
            old = a.output()
            for _ in range(7):
                self.assertEqual(a.advance((value,)), old)
            self.assertEqual(a.advance((value,)), (value,))
            self.assertEqual(b.advance((0,)), (0,))
