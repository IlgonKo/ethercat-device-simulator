"""Test instrumentation lives outside the production emulator."""
from pathlib import Path

from fmu_runtime_emulator.configuration import load_instances
from fmu_runtime_emulator.host import Host
from fmu_runtime_emulator.simulation_runtime import Simulation


class ObservedSimulation(Simulation):
    def benchmark(self, steps, cancelled):
        elapsed = super().benchmark(steps, cancelled)
        print('Measured', steps, 'steps across', self.names, 'in', elapsed, 'us')
        return elapsed

    def initialize(self):
        self.inputs = {}
        return super().initialize()

    def advance(self, target, rows, publish=None):
        if Path('/control/hold').exists():
            return False  # WD and periodic TX continue while model computation stops.
        if not super().advance(target, rows, publish):
            return False
        for name, row in zip(self.names, rows):
            if not name.startswith('analog'):
                continue
            value, = row
            old, first = self.inputs.get(name, (0, 0))
            if value != old:
                first = self.step
                self.inputs[name] = (value, first)
            if first and value and self.outputs[name][0] == value:
                ticks = self.step - first + 1
                assert ticks == 8, (name, value, ticks)
                print(name, value, 'matched at step 8')
                self.inputs[name] = (value, 0)
        return True


if __name__ == '__main__':
    with Host(load_instances(), simulation=ObservedSimulation) as host:
        host.open(('127.0.0.1', 17027))
        host.serve()
