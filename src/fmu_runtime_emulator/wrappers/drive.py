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
