"""v1 F-KR model names at the FMI boundary only."""
from ..drive import Drive, DriveInput, pp

LEGACY = {
    "quick_stop_mode": "quick_stop_option",
    "software_position_limit_min": "position_min",
    "software_position_limit_max": "position_max",
}
INPUTS = tuple(LEGACY.get(key, key) for key in DriveInput._fields)
OUTPUTS = ("status_word", "mode_display", "actual_position", "actual_velocity")
SIGNATURE = dict(zip(INPUTS, [(t, "input") for t in
                             ("UInt16", "Int8", "Int16", *(["Float64"] * 14))], strict=True))
SIGNATURE.update(zip(OUTPUTS, [(t, "output") for t in
                               ("UInt16", "Int8", "Float64", "Float64")], strict=True))


class FKr(Drive):
    def __init__(self, spec):
        super().__init__(spec, SIGNATURE)

    def benchmark(self, tick, feedback):
        # Absolute PP requires a real reference. Stay in Homing until B15 is set.
        status, mode, *_ = feedback
        if status & 0x6f == 0x27:
            if not status & 0x8000:
                return pp(0x1f if mode == 6 else 15)._replace(mode_request=6)
            if mode != 1:
                return pp(15)
        return super().benchmark(tick, feedback)

    def apply(self, row):
        for key, value in zip(INPUTS, row, strict=True):
            self.runner.set(key, value)

    def output(self):
        return tuple(self.runner.get(name) for name in OUTPUTS)
