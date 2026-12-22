"""ADR-013 column order. All angular quantities on this boundary are radians."""
from typing import NamedTuple

from ..fmi import Model


class DriveInput(NamedTuple):
    control_word: int
    mode_request: int
    quick_stop_mode: int
    target_position: float
    target_velocity: float
    profile_velocity: float
    profile_acceleration: float
    profile_deceleration: float
    quick_stop_deceleration: float
    software_position_limit_min: float
    software_position_limit_max: float
    positive_velocity_limit: float
    negative_velocity_limit: float
    position_window: float
    position_window_time: float
    jog_low_velocity: float
    jog_high_velocity: float


def pp(word, target=0.0):
    return DriveInput(word, 1, 2, target, 0., .04, 1., 1., 2., -.1, .1,
                      .1, .1, .00001, .004, .01, .02)


class Drive(Model):
    # Cancel at a common boundary without advancing just one FMU. Interlock
    # before publishing READY. The first step after START must execute Disable.
    interlock = None
    last_input = None

    def guarded_output(self):
        sw, mode, pos, vel = self.output()
        if self.interlock == "reset":
            sw = (sw & ~0x146f) | 8
        return sw, mode, pos, vel

    def cancel_motion(self):
        if self.last_input is not None:
            # Stage the native Disable, but never give one FMU a private step.
            self.apply(DriveInput(*self.last_input)._replace(control_word=0))
        self.interlock = "disable"
        self.reset_low = False

    def advance(self, row):
        self.last_input = row
        if not self.interlock:
            return super().advance(row)
        x = DriveInput(*row)
        word = x.control_word
        reset = bool(word & 0x80)
        if self.interlock in ("disable", "reset"):
            rising = self.interlock == "reset" and self.reset_low and reset
            self.reset_low = not reset
            sw, mode, pos, vel = super().advance(x._replace(control_word=128 if rising else 0))
            if abs(vel) > 1e-9 or sw & 0x6f not in (0x40, 8):
                raise RuntimeError(f"{self.spec.name}: motion cancellation not confirmed")
            self.interlock = "shutdown" if rising and not sw & 8 else "reset"
            if self.interlock == "reset":
                sw = (sw & ~0x146f) | 8
            return sw, mode, pos, vel

        # Never consume a held target during preparation. Require fresh
        # Shutdown, Switch On, and neutral Enable before passing new commands.
        command = word & 0x8f
        if command == 6:
            self.interlock = "switch"
        elif command == 7 and self.interlock in ("switch", "enable"):
            self.interlock = "enable"
        elif command == 15 and self.interlock == "enable":
            if (word & 0x30 or (x.mode_request == 3 and x.target_velocity)
                    or (x.mode_request == 8 and
                        abs(x.target_position - self.output()[2]) > 1e-9)):
                command = 7
            else:
                self.interlock = None
        else:
            command = 0
            self.interlock = "shutdown"
        return super().advance(x._replace(control_word=command))

    # Exercise the same handshake as a master, independently per axis.
    phase = 0
    direction = 1

    def benchmark(self, tick, feedback):
        status = feedback[0]
        if status & 8:
            raise RuntimeError(f"{self.spec.name}: drive fault during benchmark")
        state = status & 0x6f
        if state != 0x27:
            return pp({0x40: 6, 0x21: 7, 0x23: 15}.get(state, 6))
        if self.phase == 0 and status & 0x1000:
            self.phase = 1
        elif self.phase == 1 and not status & 0x1000 and status & 0x400:
            self.direction *= -1
            self.phase = 0
        return pp(0x3f if self.phase == 0 else 15, self.direction * .002)
