from functional_model.remote_io.adapter.fmi import CYLINDER_SIGNATURE
from ...fmi import Model


class Cylinder(Model):
    def __init__(self, spec):
        super().__init__(spec, CYLINDER_SIGNATURE, extend_command=False, retract_command=False)

    def apply(self, row):
        extend, retract = row
        self.runner.set("extend_command", bool(extend))
        self.runner.set("retract_command", bool(retract))

    def output(self):
        return self.runner.get("extended_sensor"), self.runner.get("retracted_sensor")

    def benchmark(self, tick, feedback):
        extending = (tick // 250) % 2 == 0
        return extending, not extending
