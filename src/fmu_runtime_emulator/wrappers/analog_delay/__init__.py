from functional_model.remote_io.adapter.fmi import DELAY_SIGNATURE
from ...fmi import Model


class AnalogDelay(Model):
    def __init__(self, spec):
        super().__init__(spec, DELAY_SIGNATURE, command=0)

    def apply(self, row):
        command, = row
        self.runner.set("command", command)

    def output(self):
        return (self.runner.get("feedback"),)

    def benchmark(self, tick, feedback):
        return ((-1234, 0, 1234)[tick // 10 % 3],)
