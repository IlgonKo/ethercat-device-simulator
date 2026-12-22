"""Fault injection in a disposable Emulator only. Product code has no test API."""
from pathlib import Path
import os
import subprocess
import sys
import time

from fmu_runtime_emulator.configuration import load_instances
from fmu_runtime_emulator.host import Host
from fmu_runtime_emulator.simulation_runtime import Simulation

CONTROL = Path('/control')


class TestSimulation(Simulation):
    def advance(self, target, rows, publish=None):
        if (CONTROL / 'exit').exists():
            os._exit(17)  # Abrupt loss of this child and all FMU handles.
        if (CONTROL / 'hold').exists():
            return False
        if (CONTROL / 'fail').exists() and target > self.step:
            # Last FMU fails after the preceding instances have advanced.
            def fail(row):
                raise RuntimeError("RF-032 injected partial step")
            self.models[self.names[-1]].advance = fail
        return super().advance(target, rows, publish)

    def initialize(self):
        if (CONTROL / 'init-error').exists():
            raise RuntimeError('RF-032 injected initialization failure')
        return super().initialize()


if __name__ == '__main__':
    if 'child' in sys.argv:
        with Host(load_instances(), simulation=TestSimulation) as host:
            host.open(('127.0.0.1', 17027))
            host.serve()
    else:
        rc = subprocess.call([sys.executable, __file__, 'child'])
        if rc != 17:
            sys.exit(rc or 1)
        while (CONTROL / 'exit').exists():
            time.sleep(.02)
        os.execl(sys.executable, sys.executable, __file__, 'child')
