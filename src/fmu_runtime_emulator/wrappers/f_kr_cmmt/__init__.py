"""Native F-KR v2 implements the complete ADR-013 scalar interface."""
from ..drive import Drive, DriveInput, pp

INPUTS = DriveInput._fields
OUTPUTS = ("status_word", "mode_display", "actual_position", "actual_velocity")
SIGNATURE = dict(zip(INPUTS, [(t, "input") for t in
                             ("UInt16", "Int8", "Int16", *(["Float64"] * 14))], strict=True))
SIGNATURE.update(zip(OUTPUTS, [(t, "output") for t in
                               ("UInt16", "Int8", "Float64", "Float64")], strict=True))


def validate_axis(md, mode):
    # Type, direction and scalar shape have already been checked by Fmi3Runner.
    identifier = f"FKrCmmt{mode.title()}V2"
    if mode not in ("linear", "rotary") or md.coSimulation.modelIdentifier != identifier:
        raise ValueError(f"expected {identifier}, got {md.coSimulation.modelIdentifier}")
    if md.guid != f"softesc-f-kr-cmmt-{mode}-v2":
        raise ValueError(f"unexpected {mode} v2 instantiation token")
    ports = {v.name: v.unit for v in md.modelVariables if v.causality in ("input", "output")}
    if ports.keys() != SIGNATURE.keys():
        raise ValueError(f"unexpected drive ports {sorted(ports.keys() ^ SIGNATURE.keys())}")
    distance = "m" if mode == "linear" else "rad"
    for name, unit in ports.items():
        if name == "position_window_time":
            expected = "s"
        elif "velocity" in name:
            expected = distance + "/s"
        elif name in ("profile_acceleration", "profile_deceleration", "quick_stop_deceleration"):
            expected = distance + "/s2"
        elif SIGNATURE[name][0] == "Float64":
            expected = distance
        else:
            expected = None
        if unit != expected:
            raise ValueError(f"{name}: expected unit {expected}, got {unit}")


class FKr(Drive):
    def __init__(self, spec):
        try:
            super().__init__(spec, SIGNATURE,
                             validate_description=lambda md: validate_axis(md, spec.mode))
        except Exception as exc:
            raise ValueError(f"{spec.name}: {spec.artifact.name} ({spec.mode} v2): {exc}") from exc
        self.homed = False

    def benchmark(self, tick, feedback):
        # This is a benchmark stimulus only. Normal operation forwards the DTC image.
        status, mode, *_ = feedback
        if status & 0x6f == 0x27:
            if not self.homed:
                if mode == 6 and status & 0x2000:
                    raise RuntimeError(f"{self.spec.name}: Homing error during benchmark")
                self.homed = mode == 6 and (status & 0x3400) == 0x1400
                # Release B4 in Homing before switching back to PP.
                start = mode == 6 and not self.homed
                return pp(0x1f if start else 15)._replace(mode_request=6)
            if mode != 1:
                return pp(15)
        return super().benchmark(tick, feedback)

    def apply(self, row):
        for key, value in zip(INPUTS, row, strict=True):
            self.runner.set(key, value)

    def output(self):
        return tuple(self.runner.get(name) for name in OUTPUTS)
