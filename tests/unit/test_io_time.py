"""TD-002: deterministic 10-hour boundary without wall-clock waits."""
import math
from types import SimpleNamespace
import unittest

from functional_model.remote_io.adapter.fmi import FmiIOAdapter
from functional_model.runtime.fmi.runner import Fmi3Runner


def runner(native, fixed_step=.008):
    result = Fmi3Runner.__new__(Fmi3Runner)
    result._initialized, result.failed, result.time = True, False, 0.
    result._fixed_step, result._completed_steps = fixed_step, 0
    result._fmu = native
    result.variables = {
        'command': SimpleNamespace(type='Int16', causality='input', valueReference=0),
        'feedback': SimpleNamespace(type='Int16', causality='output', valueReference=1),
    }
    return result


class NativeClock:
    """Checks native interval continuity independently, without a real solver."""
    def __init__(self):
        self.time = 0.
        self.steps = 0
        self.value = 0

    def doStep(self, start, duration):
        assert start == self.time, (start, self.time)
        assert duration > 0
        self.time = start + duration
        self.steps += 1
        assert self.time == self.steps * .008
        return False, False, False, self.time

    def setInt16(self, refs, values):
        self.value = values[0]

    def getInt16(self, refs):
        return [self.value]


class IOTimeTests(unittest.TestCase):
    def adapter(self):
        result = FmiIOAdapter.__new__(FmiIOAdapter)
        result.kind = 'analog_delay'
        result.runner = runner(NativeClock())
        return result

    def test_original_accumulation_reproduces_documented_boundary(self):
        accumulated = 0.
        for n in range(4_500_001):
            if not math.isclose(n * .008, accumulated, rel_tol=1e-10, abs_tol=1e-12):
                break
            accumulated += .008
        self.assertEqual(n, 4_422_677)

    def test_ten_hours_through_adapter_and_native_interval_contract(self):
        a = self.adapter()
        for n in range(4_500_000):
            # Same timestamp calculation used by IORuntime, never runner.time.
            value = (n % 65536) - 32768
            output = a.step({'command': value}, n * .008, .008)
            if output['feedback'] != value or a.runner.time != (n + 1) * .008:
                self.fail(f'Incorrect output/time at step {n}')
        self.assertEqual(a.runner.time, 36000.)
        self.assertEqual(a.runner._completed_steps, 4_500_000)
        for incorrect in (a.runner.time - .008, a.runner.time + .008, float('nan')):
            with self.assertRaisesRegex(ValueError, 'time differ'):
                a.step({'command': 1}, incorrect, .008)
        self.assertEqual(a.runner._fmu.steps, 4_500_000)
        self.assertFalse(a.runner.failed)

    def test_independent_clocks_pause_and_resume_without_catchup(self):
        a, b = self.adapter(), self.adapter()
        a.step({'command': 1}, 0., .008)
        for n in range(100):
            b.step({'command': 2}, n * .008, .008)
        self.assertEqual(a.runner.time, .008)
        self.assertEqual(b.runner.time, .8)
        a.step({'command': 3}, .008, .008)
        self.assertEqual(a.runner.time, .016)
        self.assertEqual(b.runner.time, .8)

    def test_failure_and_unsupported_results_do_not_commit_fixed_tick(self):
        for mode in ('exception', 'event', 'terminate', 'early'):
            a = self.adapter()
            a.step({'command': 12}, 0., .008)
            def fail(*args):
                if mode == 'exception':
                    raise RuntimeError('injected native failure')
                return mode == 'event', mode == 'terminate', mode == 'early', .016
            a.runner._fmu.doStep = fail
            with self.assertRaises(RuntimeError):
                a.step({'command': 13}, .008, .008)
            self.assertTrue(a.runner.failed)
            self.assertEqual(a.runner.time, .008)
            self.assertEqual(a.runner._completed_steps, 1)
            with self.assertRaisesRegex(RuntimeError, 'closed or failed'):
                a.runner.step(.008)

    def test_invalid_fixed_step_never_calls_native(self):
        for dt in (-1, 0, float('nan'), float('inf')):
            with self.assertRaises(ValueError):
                Fmi3Runner('unused', {}, fixed_step=dt)
        a = self.adapter()
        for dt in (.004, .016, float('nan'), 0):
            with self.assertRaises(ValueError):
                a.runner.step(dt)
        self.assertEqual(a.runner._completed_steps, 0)
        self.assertEqual(a.runner._fmu.steps, 0)
        self.assertFalse(a.runner.failed)

    def test_variable_drive_dt_preserves_existing_time_and_native_arguments(self):
        calls = []
        def native(t, dt):
            calls.append((t, dt))
            return False, False, False, t + dt
        r = runner(SimpleNamespace(doStep=native), fixed_step=None)
        expected = 0.
        for dt in (.002, .008, .0035, .017) * 1000:
            r.step(dt)
            self.assertEqual(calls[-1], (expected, dt))
            expected += dt
            self.assertEqual(r.time, expected)
