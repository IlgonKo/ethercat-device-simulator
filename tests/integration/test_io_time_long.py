"""Opt-in TD-002 native 10-hour model-time regression (no wall-clock sleep).

TD002_LONG_FMU=1 IO_TEST_FMU_DIR=model_artifacts python -m unittest     tests.integration.test_io_time_long -v
"""
import json
import os
import time
import unittest

from functional_model.remote_io.adapter.fmi import FmiIOAdapter


@unittest.skipUnless(os.environ.get('TD002_LONG_FMU') == '1', 'opt-in native 10-hour simulation')
class IOLongTimeTests(unittest.TestCase):
    def test_native_cylinder_and_delay_ten_model_hours(self):
        folder = os.environ['IO_TEST_FMU_DIR']
        adapters = {}
        for kind in ('analog_delay', 'pneumatic_double_acting'):
            adapter = FmiIOAdapter(dict(id='long_'+kind,
                preset=dict(model=kind, config={}), instance_config={}), folder)
            self.addCleanup(adapter.close)
            adapters[kind] = adapter
        started = time.monotonic()
        previous_command = 0
        max_native_error = {kind: 0. for kind in adapters}
        for n in range(4_500_000):
            command = n % 65536 - 32768
            # Change direction every 1000 steps and verify the end sensor after settling.
            extending = (n // 1000) % 2 == 0
            for kind, adapter in adapters.items():
                inputs = ({'command': command} if kind == 'analog_delay'
                          else dict(extend=extending, retract=not extending))
                result = adapter.step(inputs, n * .008, .008)
                self.assertEqual(adapter.runner.time, (n + 1) * .008)
                if kind == 'analog_delay':
                    self.assertEqual(result['feedback'], previous_command if n else 0)
                elif n % 1000 == 999:
                    self.assertEqual(result, dict(extended=extending, retracted=not extending))
            previous_command = command
            if (n + 1) % 50_000 == 0 or n in (4_422_675, 4_422_676, 4_422_677):
                for kind, adapter in adapters.items():
                    native_time = adapter.runner.get('time')
                    error = abs(native_time - adapter.runner.time)
                    max_native_error[kind] = max(max_native_error[kind], error)
                    self.assertLessEqual(error, 1e-9)
                print('TD002_NATIVE ' + json.dumps(dict(steps=n+1,
                    model_time=(n+1)*.008, elapsed_seconds=time.monotonic()-started,
                    max_native_time_error=max_native_error)), flush=True)
        for adapter in adapters.values():
            self.assertEqual(adapter.runner.time, 36000.)
            self.assertFalse(adapter.runner.failed)
