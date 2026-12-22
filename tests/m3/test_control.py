import unittest
from dataclasses import replace

from device_profile_runtime.communication.wire import (
    ERROR, MEASUREMENT, REQUEST, RESPONSE, Reason,
)
from .support import Link, C, R, MIXED, Frame, Command, Result, Status, rows


class ControlTests(unittest.TestCase):
    def setUp(self):
        self.p = Link(MIXED)
        self.p.join()
        self.c, self.r = self.p.c, self.p.r

    def test_fault_only_allows_reinitialization_and_retry(self):
        p, c, r = self.p, self.c, self.r
        p.start()
        r.fail(r.session, 23)
        p.to_c()
        self.assertFalse(c.clock_enabled)
        c.request(Command.BENCHMARK, steps=5)
        p.to_r()
        p.to_c()
        self.assertEqual(c.reply.result, Result.REJECTED)
        self.assertEqual(r.status, Status.FAULT)
        c.request(Command.INITIALIZE)
        p.to_r()
        r.finish(r.take_job(), error=2)
        p.to_c()
        self.assertEqual(c.reply.result, Result.FAILED)
        self.assertEqual(c.latest.status, Status.FAULT)
        self.assertFalse(c.prepared)
        c.request(Command.INITIALIZE)
        p.to_r()
        job = r.take_job()
        self.assertEqual(job.command, Command.INITIALIZE)
        r.finish(job, initial_rows=rows(p.models, True))
        p.down.clear()
        p.advance(251)
        p.exchange()
        self.assertIsNone(r.take_job())
        self.assertEqual((c.latest.status, c.latest.error), (Status.READY, 0))
        self.assertTrue(c.prepared)
        self.assertFalse(c.clock_enabled)

    def test_withdrawal_is_frozen_until_the_model_owner_confirms(self):
        p, c, r = self.p, self.c, self.r
        p.start()
        p.exchange(400)
        self.assertTrue(r.publish(r.session, rows(p.models, True), 23, 66))
        r.cycle()
        p.to_c()
        c.cycle(rows(p.models), withdraw=True)
        p.up.clear()  # the first withdrawal is lost
        self.assertTrue(r.publish(r.session, rows(p.models, True), 24, 67))
        r.cycle()
        p.to_c()
        c.cycle(rows(p.models), withdraw=True)
        request = Frame.decode(p.up[0])
        self.assertEqual(int.from_bytes(request.payload[:8], 'little'), 23)
        p.to_r()
        self.assertTrue(r.withdrawn)
        self.assertEqual(r.status, Status.RUNNING)
        self.assertTrue(r.retained(r.session))
        p.to_c()
        self.assertEqual((c.latest.status, c.latest.step), (Status.READY, 24))
        self.assertFalse(c.prepared)
        self.assertFalse(c.clock_enabled)
        c.confirm_retained(c.latest)
        c.request(Command.START)
        p.to_r()
        p.to_c()
        self.assertTrue(c.clock_enabled)
        r.receive(C, request.encode())
        self.assertIsNone(r.latest)
        p.exchange(25)
        self.assertEqual(r.latest.step, 25)

    def test_manual_and_automatic_benchmark_once(self):
        p, c, r = self.p, self.c, self.r
        for tx in (1, 2):
            self.assertEqual(c.request(Command.BENCHMARK, steps=100), tx)
            p.to_r()
            job = r.take_job()
            self.assertEqual(job.steps, 100)
            p.down.clear()  # lose ACCEPTED
            for _ in range(6):
                p.advance(125)
                p.exchange(1000)
                self.assertIsNone(r.latest)
                self.assertEqual(c.latest.status, Status.BENCHMARKING)
                self.assertIs(job, r.job)
                self.assertIsNone(r.take_job())
            self.assertEqual(c.reply.result, Result.ACCEPTED)
            self.assertTrue(r.finish(job, elapsed_us=23456))
            self.assertFalse(r.finish(job, elapsed_us=23456))
            p.down.clear()  # lose COMPLETED
            p.advance(250)
            p.exchange()
            self.assertEqual(c.reply.result, Result.COMPLETED)
            self.assertEqual(c.reply.data, MEASUREMENT.pack(100, 23456))
            self.assertEqual(c.latest.execution_us, 0)
            self.assertIsNone(r.job)
        p.start()
        self.assertEqual(c.reply.transaction_id, 4)
        self.assertEqual(c.latest.step, 0)

    def test_initialization_requires_both_in_either_order(self):
        for image_first in (False, True):
            p = Link()
            p.join()
            c, r = p.c, p.r
            c.request(Command.INITIALIZE)
            p.to_r()
            p.to_c()
            r.finish(r.job, initial_rows=rows(p.models, True))
            if image_first:
                p.down.reverse()
            c.receive(R, p.down.pop(0))
            self.assertFalse(c.prepared)
            with self.assertRaises(RuntimeError):
                c.request(Command.START)
            p.to_c()
            self.assertTrue(c.prepared)
            p.exchange(5000)
            self.assertIsNone(r.latest)
            self.assertEqual(r.status, Status.READY)

    def test_delayed_input_and_start_fence(self):
        p, c, r = self.p, self.c, self.r
        p.initialize()
        c.seq = 99
        c.cycle(rows(MIXED))
        old = Frame.decode(p.up.pop())
        old = replace(old, payload=(5000).to_bytes(8, "little") + old.payload[8:])
        c.seq = 109
        c.request(Command.START)
        start = Frame.decode(p.up[0])
        self.assertEqual(start.sequence, 110)
        p.to_r()
        p.to_c()
        self.assertTrue(c.clock_enabled)
        r.receive(C, old.encode())
        self.assertIsNone(r.latest)
        c.cycle(rows(MIXED), 4)
        r.receive(C, replace(start, sequence=112).encode())
        p.to_r()
        self.assertEqual((r.latest.sequence, r.latest.step), (111, 4))
        r.receive(C, old.encode())
        self.assertEqual(r.latest.step, 4)

    def test_stale_running_output_and_new_output_before_response(self):
        for image_first in (False, True):
            p = Link()
            p.join()
            p.initialize()
            c, r = p.c, p.r
            r.seq = 198
            c.request(Command.START)
            p.to_r()
            accepted, completed, image = p.down
            self.assertEqual(Frame.decode(completed).sequence, 200)
            self.assertEqual(Frame.decode(image).sequence, 201)
            old_image = replace(Frame.decode(image), sequence=199).encode()
            c.receive(R, old_image)
            c.receive(R, image if image_first else completed)
            self.assertFalse(c.clock_enabled)
            c.cycle(rows(p.models), 9000)
            p.to_r()
            self.assertEqual(r.latest.step, 0)
            c.receive(R, completed if image_first else image)
            c.receive(R, accepted)
            self.assertTrue(c.clock_enabled)
            self.assertEqual(c.reply.result, Result.COMPLETED)
            self.assertEqual(c.latest.step, 0)

    def test_lost_start_completion_no_double_execution(self):
        p, c, r = self.p, self.c, self.r
        p.initialize()
        c.request(Command.START)
        p.to_r()
        del p.down[1]
        p.to_c()
        self.assertFalse(c.clock_enabled)
        p.advance(250)
        p.exchange()
        self.assertTrue(c.clock_enabled)
        p.exchange(5)
        self.assertEqual(r.latest.step, 5)

    def test_conflict_busy_reject_and_terminal_failure(self):
        p, c, r = self.p, self.c, self.r
        c.request(Command.BENCHMARK, steps=20)
        frame = Frame.decode(p.up[0])
        p.to_r()
        p.to_c()
        job = r.job
        for tx, reason in [(1, Reason.ID_CONFLICT), (2, Reason.BUSY)]:
            r.receive(C, replace(frame, payload=REQUEST.pack(tx, 2)).encode())
            answer = Frame.decode(p.down.pop())
            self.assertEqual(RESPONSE.unpack_from(answer.payload), (tx, 2, Result.REJECTED))
            self.assertEqual(ERROR.unpack(answer.payload[8:]), (reason,))
            self.assertIs(r.job, job)
        r.finish(job, error=123)
        p.to_c()
        self.assertEqual(c.reply.result, Result.FAILED)
        self.assertEqual((c.latest.status, c.latest.error), (Status.FAULT, 123))
        r.receive(C, replace(frame, payload=REQUEST.pack(3, Command.START)).encode())
        self.assertEqual(RESPONSE.unpack_from(Frame.decode(p.down.pop()).payload)[2],
                         Result.REJECTED)

    def test_late_job_never_commits_or_refreshes_watchdog(self):
        p, c, r = self.p, self.c, self.r
        c.request(Command.INITIALIZE)
        p.to_r()
        job = r.job
        p.advance(250)
        p.to_r()
        p.to_c()
        self.assertEqual(c.reply.result, Result.ACCEPTED)
        p.advance(250)
        self.assertFalse(r.finish(job, initial_rows=rows(MIXED, True)))
        self.assertIsNone(r.job)
        self.assertEqual(c.fault, "WATCHDOG")

    def test_fault_snapshot_and_time_are_independent(self):
        p, c, r = self.p, self.c, self.r
        p.start()
        p.exchange(12)
        p.exchange(36)
        r.publish(r.session, rows(MIXED, True, 9), 24, 300)
        r.cycle()
        p.to_c()
        prior = c.latest
        self.assertEqual(prior.step, 24)
        with self.assertRaises(ValueError):
            r.publish(r.session, rows(MIXED, True)[:-1], 36, 400)
        for _ in range(8):
            p.advance(100)
            p.exchange(36)
        self.assertEqual(c.latest.rows, prior.rows)
        self.assertTrue(c.clock_enabled)
        r.fail(r.session, 42)
        p.to_c()
        self.assertEqual(c.latest.status, Status.FAULT)
        self.assertEqual(c.latest.rows, prior.rows)
        self.assertEqual(c.latest.step, 24)
        self.assertFalse(c.clock_enabled)
        self.assertIsNone(r.latest)
        self.assertEqual(c.state, "ACTIVE")
        self.assertIsNone(c.fault)

    def test_recreation_and_configuration_policy_at_host_boundary(self):
        # Stub the future RF-031 owner: RF-026 never infers a benchmark
        # request from a change of transport ID or simulation ID.
        cache = {}
        count = 0
        for models, sim, manual, expected in [
            (MIXED, 55, False, 1), (MIXED, 56, False, 1),
            (MIXED[:-1], 57, False, 2), (MIXED[:-1], 57, True, 3),
        ]:
            p = Link(models)
            p.r.simulation_id = sim
            p.join()
            self.assertEqual(p.c.latest.simulation_id, sim)
            self.assertIsNone(p.r.job)
            if models not in cache or manual:
                p.c.request(Command.BENCHMARK, steps=400)
                p.to_r()
                self.assertEqual(p.r.job.steps, 400)
                count += 1
                p.r.finish(p.r.job, elapsed_us=20000)
                p.to_c()
                cache[models] = p.c.reply.data
            p.start()
            self.assertEqual(count, expected)
            self.assertEqual(p.c.latest.rows, rows(models, True))
            self.assertEqual(p.c.latest.step, 0)

    def test_lost_running_image_cannot_enable_clock(self):
        p, c, r = self.p, self.c, self.r
        p.initialize()
        c.request(Command.START)
        p.to_r()
        p.down.pop()
        p.to_c()
        self.assertEqual(c.reply.result, Result.COMPLETED)
        self.assertFalse(c.clock_enabled)
        c.cycle(rows(MIXED), 5000)
        p.to_r()
        self.assertEqual(r.latest.step, 0)
        r.cycle()
        p.to_c()
        self.assertTrue(c.clock_enabled)
        self.assertEqual(c.latest.rows[0][0], 0x27)

    def test_wrong_id_command_length_and_previous_session(self):
        p, c, r = self.p, self.c, self.r
        c.request(Command.INITIALIZE)
        p.to_r()
        accepted = Frame.decode(p.down.pop())
        for payload in (RESPONSE.pack(3, 2, 2), RESPONSE.pack(1, 3, 2),
                        RESPONSE.pack(1, 2, 2) + b"X", b"x"):
            c.receive(R, replace(accepted, payload=payload).encode())
        c.receive(R, replace(accepted, session=accepted.session ^ 2).encode())
        self.assertIsNone(c.reply)
        r.finish(r.job, initial_rows=rows(MIXED, True))
        p.to_c()
        self.assertTrue(c.prepared)

    def test_start_with_no_implicit_servo_enable(self):
        p, c, r = self.p, self.c, self.r
        c.request(Command.INITIALIZE)
        p.to_r()
        disabled = ((0x40, 1, 0., 0.),) * 3 + rows(MIXED, True)[3:]
        r.finish(r.job, initial_rows=disabled)
        p.to_c()
        c.request(Command.START)
        p.to_r()
        p.to_c()
        self.assertTrue(c.clock_enabled)
        self.assertEqual(c.latest.rows, disabled)
        self.assertIsNone(r.latest)
