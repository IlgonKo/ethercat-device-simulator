"""RF-027 measures all participating models at the same 2 ms boundary."""
from dataclasses import dataclass
from .clock import STEP_NS

STEPS = 1000


@dataclass(frozen=True)
class Measurement:
    steps: int
    elapsed_us: int

    def __post_init__(self):
        if (type(self.steps) is not int or self.steps != STEPS or
                type(self.elapsed_us) is not int or self.elapsed_us <= 0):
            raise ValueError('Invalid benchmark result')

    @property
    def available(self):
        # 70% of measured throughput, rounded down to tenths.
        return 10 * ((self.steps * (STEP_NS // 1000) * 7) // self.elapsed_us)
