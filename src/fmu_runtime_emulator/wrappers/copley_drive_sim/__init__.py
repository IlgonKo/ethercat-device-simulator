"""Restricted PP compatibility. Unsupported requests fault only this drive."""
import math

from functional_model.cia402_drive.model_definitions.copley_drive_sim import SIGNATURE
from ..drive import Drive, DriveInput


class Copley(Drive):
    def __init__(self, spec):
        super().__init__(spec, SIGNATURE)
        # Same fixed native count resolution as the existing linear / degree presets.
        self.counts = 1e6 if spec.mode == "linear" else 1e6 * 180 / math.pi
        self.inject_fault = False
        self.inhibited = True
        self.previous = 0

    def apply(self, row):
        x = DriveInput(*row)
        cw = x.control_word & ~0x100  # Halt is not modeled.
        target = round(x.target_position * self.counts)
        invalid = (x.mode_request not in (0, 1) or not -(2**31) <= target < 2**31
                   or x.profile_acceleration != x.profile_deceleration
                   or x.profile_acceleration <= 0 or x.profile_velocity <= 0)
        fault = invalid or self.inject_fault
        enabled = self.runner.get("StatusWord") & 0x6f == 0x27
        if fault or not enabled or cw & 15 != 15:
            self.inhibited = True
        elif cw & 0x10 and not self.previous & 0x10:
            self.inhibited = False
        self.previous = cw
        # The FMU can retain its previous target across Disable. Mask held PP
        # starts until a fresh edge, and never forward an out-of-range value.
        values = {
            "ControlWord": (cw & ~0x10 if self.inhibited else cw),
            "ModesOfOp": 1 if invalid else x.mode_request,
            "TargetPosition": 0 if invalid else target,
            "TargetVelocity": 0, "TargetTorque": 0, "FaultInject": fault,
            "ProfileVelocity": 0. if self.inhibited else x.profile_velocity * self.counts,
            "ProfileAcceleration": 1. if invalid else x.profile_acceleration * self.counts,
        }
        for name, value in values.items():
            self.runner.set(name, value)

    def output(self):
        get = self.runner.get
        return (get("StatusWord") | 0x8000, get("ModesDisplay"),
                get("ActualPosition") / self.counts, get("ActualVelocity") * .1 / self.counts)
