"""The only FMPy backend used by the emulator."""
from functional_model.runtime.fmi.runner import Fmi3Runner

STEP = 0.002


class Model:
    def __init__(self, spec, signature, **initial):
        self.spec = spec
        self.runner = Fmi3Runner(spec.artifact, signature, spec.name,
                                 initial_values=spec.settings | initial, fixed_step=STEP)

    def advance(self, row):
        self.apply(row)
        self.runner.step(STEP)
        return self.output()

    def close(self):
        self.runner.close()
