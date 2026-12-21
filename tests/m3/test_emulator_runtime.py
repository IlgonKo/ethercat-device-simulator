import unittest

from fmu_runtime_emulator.configuration import load_instances
from fmu_runtime_emulator.simulation_runtime import Simulation, Cancelled
from fmu_runtime_emulator.wrappers import create
from fmu_runtime_emulator.wrappers.drive import pp
from .test_emulator_models import mixed, native


@native
class SimulationTest(unittest.TestCase):
    def test_common_clock_duplicate_and_skipped_target(self):
        with Simulation(load_instances()) as sim:
            sim.select(["loader2", "virtual-axis-0", "virtual-axis-1", "virtual-axis-2"])
            initial_id = sim.simulation_id
            sim.initialize()
            self.assertEqual(sim.simulation_id, initial_id)
            for target in (1, 1, 9, 5, 50):
                while sim.advance(target, ((1, 0), pp(6), pp(0), pp(0))):
                    pass
            self.assertEqual(sim.step, 50)
            self.assertEqual(sim.rows[0], (True, False))
            self.assertEqual([m[0] for m in sim.rows[1:]], [33, 64, 64])
            for name in sim.names:
                self.assertEqual(sim.models[name].runner.time, .1)
            self.assertEqual(sim.models["loader1"].runner.time, 0)
            self.assertGreater(sim.elapsed_us, 0)

    def test_mixed_benchmark_and_recreation(self):
        with Simulation(mixed()) as sim, Simulation(mixed()) as fresh:
            original = sim.simulation_id
            models = tuple(sim.models.values())
            self.assertGreater(sim.benchmark(520), 0)
            self.assertEqual(sim.rows, fresh.rows)
            self.assertEqual((sim.step, sim.elapsed_us), (0, 0))
            for model in models:
                self.assertEqual(model.runner.time, 1.04)
            with self.assertRaises(RuntimeError):
                sim.advance(1, ())
            self.assertEqual(sim.initialize(), fresh.rows)
            self.assertNotEqual(sim.simulation_id, original)
            for model in models:
                with self.assertRaises(RuntimeError):
                    model.output()
            for tick in range(1, 13):
                rows = (pp(6), pp(0), pp(6), (0, 1), (-9,))
                for fleet in (fresh, sim):
                    fleet.advance(tick, rows)
                self.assertEqual(sim.rows, fresh.rows)
                self.assertEqual(sim.rows[-1], (0 if tick < 8 else -9,))

    def test_failure_is_not_a_partial_step(self):
        with Simulation(mixed()) as sim:
            inputs = (pp(6), pp(7), pp(6), (1, 0), (1,))
            sim.advance(1, inputs)
            snapshot = sim.rows, sim.step, sim.elapsed_us
            with self.assertRaises(RuntimeError):
                sim.advance(2, (pp(7), *inputs[1:-1], (32768,)))
            self.assertEqual((sim.rows, sim.step, sim.elapsed_us), snapshot)
            with self.assertRaises(RuntimeError):
                sim.advance(2, inputs)
            sim.initialize()
            self.assertEqual(sim.step, 0)

    def test_cancelled_trial_cannot_run(self):
        with Simulation(mixed()) as sim:
            with self.assertRaises(Cancelled):
                sim.benchmark(1000, lambda: sim.models["x"].runner.time >= .012)
            self.assertTrue(sim.trial)
            sim.initialize()
            self.assertEqual(sim.models["x"].runner.time, 0)

    def test_cleanup_on_partial_open(self):
        opened = []
        def factory(spec):
            if opened:
                raise ValueError("injected load failure")
            opened.append(create(spec))
            return opened[0]
        with self.assertRaisesRegex(ValueError, "load failure"):
            Simulation(mixed(), factory)
        with self.assertRaises(RuntimeError):
            opened[0].output()
