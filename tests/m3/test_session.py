import unittest
from dataclasses import replace

from .support import Link, C, R, MIXED, SINGLE, Frame, Kind, rows


class SessionTests(unittest.TestCase):
    def test_both_start_orders_wait_for_models_and_subset(self):
        p = Link(SINGLE, MIXED + SINGLE)
        p.r.ready_to_connect = False
        p.c.connect(R)
        p.to_r()
        self.assertFalse(p.down)
        p.advance(999)
        self.assertFalse(p.up)
        p.r.ready_to_connect = True
        p.advance(1)
        p.to_r()
        p.to_c()
        self.assertEqual(p.r.outputs.names, ["drive"])
        self.assertEqual(p.c.state, "READY")
        self.assertIsNone(p.c.cycle(rows(SINGLE)))
        self.assertFalse(p.up)
        p.r.publish(p.r.session, rows(SINGLE, True), 0, 0)
        p.r.cycle()
        p.down.clear()
        p.advance(2000)
        p.r.cycle()
        p.to_c()
        self.assertEqual(p.c.state, "ACTIVE")
        self.assertEqual(p.c.latest.wd, 0)
        p.exchange()
        self.assertEqual(p.c.latest.wd, 2)

    def test_reject_codes_no_automatic_configuration_retry(self):
        for code in range(1, 7):
            p = Link()
            p.c.connect(R)
            f = Frame.decode(p.up.pop())
            raw = bytearray(f.payload)
            if code in (2, 3, 4, 5):
                raw[{2: 1, 3: 6, 4: 8, 5: 10}[code]] ^= 1
            f = replace(f, payload=bytes(raw)*(2 if code == 6 else 1),
                        version=2 if code == 1 else 1, count=2 if code == 6 else 1)
            p.r.receive(C, f.encode())
            response = Frame.decode(p.down[0])
            self.assertEqual(response.kind, Kind.SESSION_REJECTED)
            self.assertEqual(response.payload[0], code)
            p.to_c()
            p.advance(10000)
            self.assertEqual(p.c.state, "FAULT")
            self.assertFalse(p.up)

    def test_retry_same_id_after_loss_and_competing_session(self):
        p = Link()
        p.c.connect(R)
        req = Frame.decode(p.up[0])
        p.to_r()
        p.down.clear()
        p.advance(1000)
        self.assertEqual(Frame.decode(p.up[0]).session, req.session)
        p.to_r()
        p.to_c()
        self.assertEqual(p.r.deadline, 5000)
        self.assertEqual(p.c.deadline, 6000)
        p.r.receive(C, replace(req, session=req.session ^ 1).encode())
        self.assertEqual(Frame.decode(p.down[-1]).payload[0], 7)
        p.r.receive(C, replace(req, payload=req.payload.replace(b"drive", b"other")).encode())
        self.assertEqual(Frame.decode(p.down[-1]).kind, Kind.SESSION_REJECTED)
        p.to_c()
        self.assertEqual(p.c.state, "READY")
        p.advance(4000)
        self.assertEqual(p.r.fault, "FIRST_INPUT")
        p.r.receive(C, req.encode())
        self.assertFalse(p.down)
        p.advance(9999)
        p.r.receive(C, req.encode())
        self.assertFalse(p.down)
        p.advance(1)
        p.r.receive(C, req.encode())
        self.assertTrue(p.down)

    def test_busy_retry_new_session(self):
        p = Link()
        p.c.connect(R)
        req = Frame.decode(p.up[0])
        p.r.receive(C, replace(req, session=req.session ^ 1).encode())
        p.down.clear()
        p.to_r()
        p.to_c()
        self.assertEqual(p.c.fault, "SESSION_BUSY")
        p.advance(1000)
        self.assertNotEqual(Frame.decode(p.up[0]).session, req.session)

    def test_initial_timeout_duplicates_do_not_extend(self):
        p = Link()
        p.c.connect(R)
        req = p.up[0]
        p.to_r()
        p.to_c()
        p.advance(4999)
        p.r.receive(C, req)
        p.to_c()
        self.assertEqual(p.c.state, "READY")
        p.advance(1)
        self.assertEqual((p.c.fault, p.r.fault), ("FIRST_OUTPUT", "FIRST_INPUT"))

    def test_first_input_loss(self):
        p = Link()
        p.c.connect(R)
        p.to_r()
        p.to_c()
        p.initial()
        p.c.cycle(rows(SINGLE))
        p.up.clear()
        p.advance(499)
        p.r.cycle()
        p.to_c()
        p.advance(1)
        self.assertEqual(p.c.fault, "WATCHDOG")
        self.assertIsNone(p.r.fault)
        p.advance(4500)
        self.assertEqual(p.r.fault, "FIRST_INPUT")

    def test_counter_wrap_skips_and_stale_images(self):
        p = Link()
        p.join()
        p.c.wd = 65533
        for wd in [65535, 0, 1]:
            p.advance(100)
            p.exchange()
            self.assertEqual(p.c.latest.wd, wd)
        for _ in range(3):
            p.c.cycle(rows(SINGLE))
        p.up.reverse()
        p.to_r()
        p.r.cycle()
        p.to_c()
        self.assertEqual(p.c.latest.wd, 4)
        for _ in range(4):
            p.advance(100)
            p.r.cycle()
            p.to_c()
        self.assertEqual(p.c.state, "ACTIVE")
        p.advance(100)
        self.assertEqual(p.c.fault, "WATCHDOG")

    def test_each_one_way_loss_and_recover(self):
        for drop_up in (False, True):
            p = Link()
            p.join()
            p.start()
            p.exchange(10)
            p.r.cycle()
            stale = p.down.pop()
            sid = p.r.session
            for _ in range(4):
                p.advance(100)
                p.c.cycle(rows(SINGLE), 11)
                if not drop_up:
                    p.to_r()
                p.r.cycle()
                if drop_up:
                    p.to_c()
                p.up.clear()
                p.down.clear()
            p.advance(100)
            self.assertEqual(p.c.fault, "WATCHDOG")
            self.assertIsNone(p.c.latest)
            self.assertFalse(p.c.clock_enabled)
            self.assertIsNone(p.c.cycle(rows(SINGLE)))
            p.advance(400)
            self.assertEqual(p.r.fault, "WATCHDOG")
            self.assertFalse(p.r.cycle())
            self.assertIsNone(p.r.latest)
            p.advance(600)
            p.to_r()
            p.to_c()
            self.assertNotEqual(sid, p.r.session)
            p.c.receive(R, stale)
            self.assertIsNone(p.c.latest)
            p.initial()
            self.assertFalse(p.c.clock_enabled)
            self.assertFalse(p.c.prepared)
            self.assertEqual(p.c.latest.simulation_id, 55)
            p.start()
            p.exchange(1)
            self.assertEqual(p.r.latest.step, 1)

    def test_unsolicited_sender_and_order_change(self):
        p = Link(MIXED)
        p.join()
        p.start()
        p.exchange(1)
        prior = p.r.latest
        p.c.cycle(rows(MIXED), 5)
        raw = p.up.pop()
        p.r.receive(("127.0.0.2", C[1]), raw)
        f = Frame.decode(raw)
        # Two drive blocks with identical types and lengths but different names.
        d = f.payload
        p.r.receive(C, replace(f, payload=d[:8]+d[144:280]+d[8:144]+d[280:]).encode())
        self.assertIs(p.r.latest, prior)
        p.r.receive(C, raw)
        self.assertEqual(p.r.latest.step, 5)

    def test_lost_first_input_recovered_by_next_cycle(self):
        p = Link()
        p.c.connect(R)
        p.to_r()
        p.to_c()
        p.initial()
        p.c.cycle(rows(SINGLE))
        p.up.clear()
        p.advance(480)
        p.exchange()
        self.assertEqual(p.c.latest.wd, 3)
        self.assertEqual(p.c.deadline, 980)
        p.advance(20)
        self.assertEqual(p.c.state, "ACTIVE")
