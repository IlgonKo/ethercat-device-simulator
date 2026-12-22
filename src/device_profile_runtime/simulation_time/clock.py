"""Integer model-time integration independent of host and IPC polling rates."""
STEP_NS = 2_000_000
UNITY = 100


class SimulationClock:
    def __init__(self):
        self.applied = UNITY
        self.target = self.remainder = 0
        self.last_ns = None

    def advance(self, now, ratio):
        if self.last_ns is not None:
            delta = now - self.last_ns
            if delta < 0:
                raise ValueError('monotonic clock regressed')
            steps, self.remainder = divmod(self.remainder + delta * ratio, STEP_NS * UNITY)
            self.target += steps
        self.applied = ratio
        self.last_ns = now
        return self.target
