import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from fmu_runtime_emulator.configuration import DRIVES, IO, ROOT, load_instances


class ConfigTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for f in set(DRIVES.values()) | {v[1] for v in IO.values()}:
            (self.root / f).touch()

    def load(self, items, **kw):
        path = self.root / "models.json"
        path.write_text(json.dumps(dict(schema_version=1, instances=items)))
        return load_instances(path, artifacts=self.root, **kw)

    def test_layout(self):
        demo = load_instances(artifacts=self.root)
        self.assertEqual([s.interface for s in demo], [1, 1, 1, 257, 257])
        self.assertIsNot(demo[-1].settings, demo[-2].settings)
        mixed = load_instances(ROOT / "emulator/mixed.json", artifacts=self.root)
        self.assertEqual(len({s.artifact for s in mixed}), 5)
        self.assertEqual(mixed[1].mode, "rotary")

    def test_v2_only_with_axis_diagnostics(self):
        folder = self.root / "catalog"
        folder.mkdir()
        for mode in ("linear", "rotary"):
            preset_id = "f_kr_cmmt_" + mode
            axis = dict(name="axis_" + mode, preset=preset_id)
            spec, = self.load([axis])
            self.assertEqual(spec.artifact.name, f"FKrCmmt{mode.title()}-v2-linux.fmu")
            legacy = spec.artifact.name.replace("-v2", "")
            (self.root / legacy).touch()
            spec.artifact.unlink()
            with self.assertRaisesRegex(FileNotFoundError, axis["name"] + ".*" + spec.artifact.name):
                self.load([axis])
            spec.artifact.touch()
            preset = next((ROOT / "emulator/model_presets").rglob(preset_id + ".json"))
            data = json.loads(preset.read_text())
            (folder / "only.json").write_text(json.dumps(dict(data, fmu=legacy)))
            with self.assertRaisesRegex(ValueError, axis["name"] + ".*requires.*v2"):
                self.load([axis], presets=folder)

    def test_invalid_instances(self):
        axis = dict(name="x", preset="f_kr_cmmt_linear")
        for items in ([], [axis, axis], [dict(axis, name="bad name")],
                      [dict(axis, preset="unknown")], [dict(axis, mode="linear")],
                      [dict(axis, instance_config={"initial_position": 1})],
                      [dict(name="a", preset="cylinder_100mm", instance_config={"initial_position": .2})],
                      [dict(name="a", preset="cylinder_100mm", instance_config={"opposing_force": float("nan")})]):
            with self.subTest(items=items), self.assertRaises(ValueError):
                self.load(items)
        with self.assertRaises(FileNotFoundError):
            load_instances(artifacts=self.root / "missing")

    def test_preset_binding_and_duplicates(self):
        folder = self.root / "catalog"
        folder.mkdir()
        preset = json.loads(next((ROOT / "emulator/model_presets").rglob("f_kr_cmmt_linear.json")).read_text())
        for key, val in (("wrapper", "other"), ("fmu", "../x.fmu"), ("config", {"mode": "rotary"})):
            (folder / "x.json").write_text(json.dumps({**preset, key: val}))
            with self.assertRaises(ValueError):
                load_instances(presets=folder, artifacts=self.root)
        for name in ("x", "y"):
            (folder / (name + ".json")).write_text(json.dumps(preset))
        with self.assertRaisesRegex(ValueError, "duplicate preset"):
            load_instances(presets=folder, artifacts=self.root)
