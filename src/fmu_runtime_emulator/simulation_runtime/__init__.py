"""One model owner, one clock. Only complete images leave this module."""
from contextlib import ExitStack
import math
import secrets
from time import perf_counter_ns

from ..wrappers import create
from ..communication.wire import DRIVE


class Cancelled(Exception):
    """The requesting session has gone away."""


class Simulation:
    def __init__(self, specs, factory=create):
        self.specs = {s.name: s for s in specs}
        self.factory = factory
        self.names = tuple(self.specs)
        self.resources = ExitStack()
        self._rebuild()

    def _rebuild(self):
        self.failed = True
        self.resources.close()
        with ExitStack() as stack:
            models = {}
            for name, spec in self.specs.items():
                model = self.factory(spec)
                stack.callback(model.close)
                models[name] = model
            outputs = {name: self._check(model.output()) for name, model in models.items()}
            self.resources = stack.pop_all()
        self.models, self.outputs = models, outputs
        self.simulation_id = secrets.randbits(64) or 1
        self.step = self.elapsed_ns = 0
        self.trial = self.failed = self.interrupted = False

    @staticmethod
    def _check(row):
        if not all(math.isfinite(v) for v in row):
            raise ValueError("nonfinite model feedback")
        return tuple(row)

    def select(self, names):
        """Session order is independent of catalog order and may be a subset."""
        names = tuple(names)
        if not names or len(names) != len(set(names)) or not self.specs.keys() >= set(names):
            raise ValueError("invalid instance selection")
        if self.step and not self.failed and set(names) != set(self.names):
            raise ValueError("cannot change the running model set without reinitialization")
        self.names = names

    @property
    def rows(self):
        return tuple(self.outputs[name] for name in self.names)

    @property
    def elapsed_us(self):
        return self.elapsed_ns // 1000

    def _calculate(self, rows):
        if len(rows) != len(self.names):
            raise ValueError("incomplete model inputs")
        # Native steps cannot be rolled back. Discard a partially computed image
        # and prohibit further advances on any of its instances after a failure.
        try:
            return tuple(self._check(self.models[name].advance(row))
                         for name, row in zip(self.names, rows, strict=True))
        except Exception as exc:
            self.failed = True
            raise RuntimeError(f"model step failed: {exc}") from exc

    def advance(self, target, rows, publish=None):
        """Advance at most once so the host can re-sample inputs and WD each step."""
        if self.failed or self.trial or self.interrupted:
            raise RuntimeError("simulation is not ready for operation")
        if target <= self.step:
            return False
        start = perf_counter_ns()
        result = self._calculate(rows)
        elapsed = self.elapsed_ns + (perf_counter_ns() - start)
        # A session may expire during doStep. Never leak the discarded output
        # into a new session. Recreate before using these native handles again.
        if publish and not publish(result, self.step + 1, elapsed // 1000):
            self.interrupted = True
            return False
        self.elapsed_ns = elapsed
        self.outputs.update(zip(self.names, result))
        self.step += 1
        return True

    def benchmark(self, steps, cancelled=lambda: False):
        if self.failed or steps <= 0:
            raise ValueError("invalid benchmark state or length")
        if self.trial or self.step or self.interrupted:
            self._rebuild()
        self.trial = True
        models = [self.models[name] for name in self.names]
        outputs = self.rows
        start = perf_counter_ns()
        for tick in range(steps):
            if cancelled():
                raise Cancelled()
            inputs = tuple(m.benchmark(tick, out) for m, out in zip(models, outputs))
            outputs = self._calculate(inputs)
        return max(1, (perf_counter_ns() - start) // 1000)

    def cancel_motion(self):
        """Fence the whole committed generation. A partial step needs rebuild."""
        if self.failed or self.interrupted or self.trial:
            raise RuntimeError("inconsistent model state")
        for name in self.names:
            model = self.models[name]
            drive = self.specs[name].interface == DRIVE
            current = model.guarded_output() if drive else model.output()
            if self._check(current) != self.outputs[name]:
                raise RuntimeError(f"{name}: inconsistent model output")
            if drive:
                model.cancel_motion()

    def initialize(self):
        # A reconnect alone never calls this. Explicit initialization restores
        # initial conditions even for FMUs without state serialization or reset.
        if self.trial or self.step or self.interrupted or self.failed:
            self._rebuild()
        return self.rows

    def close(self):
        self.failed = True
        self.resources.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
