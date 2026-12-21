"""Resolve local model instances without reading the DTC project or environment."""
from dataclasses import dataclass
import json
import math
from pathlib import Path

from ..communication.wire import CYLINDER, DELAY, DRIVE, Layout, name_bytes

ROOT = Path(__file__).resolve().parents[3]
DRIVES = {
    ("f_kr_cmmt", "linear"): "FKrCmmtLinear-v2-linux.fmu",
    ("f_kr_cmmt", "rotary"): "FKrCmmtRotary-v2-linux.fmu",
    ("copley_drive_sim", "linear"): "CopleyDriveSim-linux.fmu",
    ("copley_drive_sim", "rotary"): "CopleyDriveSim-linux.fmu",
}
IO = {
    "pneumatic_double_acting": (CYLINDER, "SoftESCDoubleActingCylinder-fmi3-web.fmu"),
    "analog_delay": (DELAY, "SoftESCAnalogDelay-linux.fmu"),
}


@dataclass(frozen=True)
class Instance:
    name: str
    model: str
    interface: int
    artifact: Path
    mode: str | None
    settings: dict


def _object(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError("duplicate JSON key")
    return data


def _read(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=_object)
    except ValueError as exc:
        raise ValueError(f"{path}: {exc}") from exc


def _fields(data, required, optional=()):
    if not isinstance(data, dict) or set(required) - data.keys() or data.keys() - set(required) - set(optional):
        raise ValueError(f"expected fields {required}, optional {optional}")


def _name(value):
    if not isinstance(value, str):
        raise ValueError("expected an instance or preset name")
    name_bytes(value)
    return value


def _numbers(data):
    if any(type(v) not in (float, int) or not math.isfinite(v) for v in data.values()):
        raise ValueError("expected finite numeric settings")


def _preset(data):
    if not isinstance(data, dict) or type(data.get("schema_version")) is not int:
        raise ValueError("missing preset version")
    common = ("schema_version", "id", "model", "config")
    if data["schema_version"] == 2:
        _fields(data, (*common, "fmu", "wrapper"))
        model, cfg = _name(data["model"]), data["config"]
        _fields(cfg, ("mode",))
        mode = _name(cfg["mode"])
        expected = DRIVES.get((model, mode))
        if not expected or data["wrapper"] != model:
            raise ValueError(f"incompatible drive {model}, mode {mode} or wrapper {data['wrapper']}")
        if data["fmu"] != expected:
            raise ValueError(f"{model} {mode} requires {expected}, got {data['fmu']}")
        return model, DRIVE, expected, mode, {}

    # v1 IO presets are read in place. Never add drive files to the v1 tree.
    _fields(data, common)
    model, cfg = _name(data["model"]), data["config"]
    if data["schema_version"] != 1 or model not in IO:
        raise ValueError("unsupported IO preset or version")
    code, filename = IO[model]
    if code == DELAY:
        _fields(cfg, ("delay_seconds",))
        _numbers(cfg)
        if not 0 <= cfg["delay_seconds"] <= 10:
            raise ValueError("invalid delay_seconds")
    else:
        minimum = dict(stroke=.001, piston_diameter=.001, rod_diameter=0,
                       moving_mass=.001, sensor_width=.00001)
        _fields(cfg, minimum)
        _numbers(cfg)
        if (any(cfg[k] < v for k, v in minimum.items())
                or cfg["rod_diameter"] >= cfg["piston_diameter"]
                or cfg["sensor_width"] > cfg["stroke"]):
            raise ValueError("invalid cylinder geometry or mass")
    return model, code, filename, None, cfg


def load_instances(models=ROOT / "emulator/models.json", *,
                   presets=ROOT / "emulator/model_presets", io_presets=ROOT / "model_presets",
                   artifacts=ROOT / "model_artifacts"):
    data = _read(Path(models))
    _fields(data, ("schema_version", "instances"))
    if type(data["schema_version"]) is not int or data["schema_version"] != 1:
        raise ValueError("unsupported instance schema")
    if not isinstance(data["instances"], list) or not data["instances"]:
        raise ValueError("nonempty instance list required")
    instances = data["instances"]
    users = {}
    for item in instances:
        _fields(item, ("name", "preset"), ("instance_config",))
        users.setdefault(_name(item["preset"]), []).append(_name(item["name"]))

    catalog = {}
    for folder in (presets, io_presets):
        for path in sorted(Path(folder).rglob("*.json")):
            data = _read(path)
            key = data.get("id") if isinstance(data, dict) else None
            try:
                _name(key)
                entry = _preset(data)
                if key in catalog:
                    raise ValueError(f"duplicate preset {key}")
                catalog[key] = entry
            except ValueError as exc:
                names = users.get(key, []) if isinstance(key, str) else []
                scope = f"{', '.join(names)}: " if names else ""
                raise ValueError(f"{scope}{path}: {exc}") from exc

    result = []
    for item in instances:
        name, key = item["name"], item["preset"]
        if key not in catalog:
            raise ValueError(f"{name}: unknown preset {key}")
        model, code, filename, mode, cfg = catalog[key]
        artifact = Path(artifacts) / filename
        if not artifact.is_file():
            raise FileNotFoundError(f"{name}: missing FMU {artifact}")
        extra = item.get("instance_config", {})
        allowed = ("supply_gauge_pressure", "opposing_force", "initial_position")
        _fields(extra, (), allowed if code == CYLINDER else ())
        _numbers(extra)
        if code == CYLINDER and (extra.get("supply_gauge_pressure", 0) < 0
                                 or not 0 <= extra.get("initial_position", 0) <= cfg["stroke"]):
            raise ValueError(f"{name}: invalid pressure or initial position")
        result.append(Instance(name, model, code, artifact, mode, cfg | extra))
    layout = [(spec.name, spec.interface) for spec in result]
    Layout(layout, False)
    Layout(layout, True)
    return tuple(result)
