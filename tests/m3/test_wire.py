"""Independent byte fixtures from ADR-012 / ADR-013 (no codec-generated oracle)."""
import unittest
from dataclasses import replace

from device_profile_runtime.communication import wire as dtc
from fmu_runtime_emulator.communication import wire as external
from .support import C, R, DEMO, MIXED, Link, rows, Frame


class CodecTests(unittest.TestCase):
    def test_all_seven_golden_vectors(self):
        # Header uses little endian session=1, sequence=2, no padding.
        common = "0100000000000000 0200000000000000"
        golden = [
            (16, 1, 0, "0100 0800 0000", "0161 0102 0200 0200"),
            (17, 0, 0, "0000 0000 0000", ""),
            (18, 0, 0, "0000 0400 0000", "0200 01 61"),
            (32, 0, 0, "0000 0a00 0000", "04030201 0100 64000000"),
            (33, 0, 0, "0000 0800 0000", "04030201 0300 0200"),
            (1, 1, 0x1234, "0100 1000 3412", "0c00000000000000 0161 0102 0200 fdff"),
            (2, 1, 0, "0100 2400 0000", "0800000000000000 f401000000000000"
             " 0900000000000000 0300 0000 0161 0102 0200 0080"),
        ]
        for code, count, wd, tail, payload in golden:
            raw = bytes.fromhex(f"0100 {code:02x}00 {common} {tail} {payload}")
            for mod in (dtc, external):
                frame = mod.Frame(mod.Kind(code), 1, 2, bytes.fromhex(payload), count, wd)
                self.assertEqual(frame.encode(), raw)
                self.assertEqual(mod.Frame.decode(raw), frame)
                if code in (1, 2):
                    layout = mod.Layout([("a", 513)], code == 2)
                    values = ((12,), ((-3,),)) if code == 1 else (
                        (8, 500, 9, 3, 0), ((-32768,),))
                    self.assertEqual(layout.unpack(frame), values)
                    self.assertEqual(layout.pack(*values), frame.payload)
                elif code == 16:
                    self.assertEqual(mod.descriptors(frame), [("a", 513, 2, 2)])

    def test_layout_and_sizes(self):
        p = Link(DEMO)
        p.c.connect(R)
        self.assertEqual(len(p.up[0]), 117)
        p.to_r()
        self.assertEqual(len(p.down[0]), 26)
        p.to_c()
        p.initial()
        p.c.cycle(rows(DEMO))
        self.assertEqual(len(p.up[0]), 470)
        self.assertEqual(p.up[0][34:58], bytes.fromhex(
            "0e 7669727475616c2d617869732d30 0100 7500 0f00 fd feff"))
        self.assertEqual(p.up[0][58:66], bytes.fromhex("000000000000f03f"))
        p.r.cycle()
        self.assertEqual(len(p.down[0]), 196)
        self.assertEqual(p.down[0][54], 14)

    def test_bounds_and_validation(self):
        for mod in (dtc, external):
            for name in ["", "_x", "a.b", "한", "a"*65, "-1", "a\x00"]:
                with self.assertRaises(ValueError):
                    mod.Layout([(name, 1)], True)
            mod.Layout([("1"+"_"*63, 1)], True)
            with self.assertRaises(ValueError):
                mod.Layout([("x", 1), ("x", 257)], True)
            with self.assertRaises(ValueError):
                mod.Layout([("x", 257)], False).pack((0,), [(2, 0)])
            with self.assertRaises(ValueError):
                mod.Layout([("x", 1)], True).pack((0,)*5, [(0, 0, float("inf"), 0)])
            with self.assertRaises(ValueError):
                mod.Layout([("x", 513)], True).pack((0,)*5, [])
            with self.assertRaises(ValueError):
                mod.Layout([(f"ax{i}", 1) for i in range(600)], False)

    def test_invalid_does_not_advance_snapshot_or_wd(self):
        p = Link(MIXED)
        p.join()
        prior, deadline = p.c.latest, p.c.deadline
        p.advance(300)
        p.c.cycle(rows(MIXED))
        p.to_r()
        p.r.cycle()
        raw = p.down.pop()
        f = Frame.decode(raw)
        for packet in (raw[:-1], raw+b"\0", b"", b"abc", replace(f, count=2).encode(),
                       replace(f, session=1).encode(), replace(f, version=2).encode(),
                       replace(f, sequence=prior.sequence).encode()):
            p.c.receive(R, packet)
        for offset in (50, 54, 55, 69, 71, 54 + 38*3 + 12):
            bad = bytearray(raw)
            bad[offset] = 99
            p.c.receive(R, bytes(bad))
        p.c.receive(C, raw)
        self.assertIs(p.c.latest, prior)
        self.assertEqual(p.c.deadline, deadline)
        p.c.receive(R, raw)
        self.assertEqual(p.c.latest.sequence, f.sequence)
        self.assertEqual(p.c.deadline, 800)

    def test_fragments_out_of_order_and_lost(self):
        p = Link(MIXED, limit=100)
        p.join()
        p.start()
        p.c.cycle(rows(MIXED), 12)
        fragments = p.up[:]
        self.assertGreater(len(fragments), 2)
        self.assertLessEqual(max(map(len, fragments)), 100)
        p.up = fragments[1:]
        p.to_r()
        self.assertIsNone(p.r.latest)
        p.advance(251)
        p.r.receive(C, fragments[0])
        self.assertIsNone(p.r.latest)
        p.c.cycle(rows(MIXED), 24)
        p.up = [p.up[-1]] + p.up[::-1]
        p.to_r()
        self.assertEqual(p.r.latest.step, 24)
        p.up = fragments
        p.to_r()
        self.assertEqual(p.r.latest.step, 24)
        p.r.cycle()
        saved = p.c.latest
        bad = bytearray(p.down[0])
        bad[-1] ^= 1
        p.down[0] = bytes(bad)
        p.to_c()
        self.assertIs(p.c.latest, saved)
        p.r.cycle()
        p.down.reverse()
        p.to_c()
        self.assertGreater(p.c.latest.sequence, saved.sequence)
