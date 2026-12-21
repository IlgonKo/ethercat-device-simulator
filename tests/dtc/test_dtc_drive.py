"""RF-029. Exercise both ends of the datagram contract without loading an FMU."""
import math
from pathlib import Path
import struct
import tempfile
import unittest

from device_profile_runtime.configuration import parse
from device_profile_runtime.devices import ProfileStore
from device_profile_runtime.runtime import Runtime
from functional_model.configuration import read_env
from functional_model.ipc.server import dispatch_request
from tests.m3.support import Link
from .test_dtc_devices import EXAMPLE


class DriveFixture:
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        env = {k: v for k, v in read_env(EXAMPLE).items()
               if not k.startswith("DEVICE_SIMULATOR_IO_")}
        env.update(DEVICE_SIMULATOR_BUS="0:axis:cia402-drive,1:axis:cia402-drive",
                   DEVICE_SIMULATOR_AXIS_NAMES="0:x,1:r",
                   DEVICE_SIMULATOR_AXIS_MODES="0:linear,1:rotary")
        cfg = parse(env, root)
        self.link = Link(cfg.interfaces)
        self.now = 0
        self.runtime = Runtime(cfg, self.enterContext(ProfileStore(root)),
                               client=self.link.c, clock_ns=lambda: self.now,
                               target_step=lambda image: image.step + 1)
        self.addCleanup(self.runtime.close)
        self.link.join()
        self.link.start()
        self.seq = 0

    def send(self, x=0, r=0, *, extra=(), inactive=False, same=False):
        if not same:
            self.seq += 1
        items = []
        for i, word in enumerate((x, r)):
            values = [dict(index=0x6040, subindex=0, data=struct.pack("<H", word).hex())]
            if not i:
                values.extend(extra)
            active = i != 0 or not inactive
            items.append(dict(sequence=self.seq, slave_index=i, active=active,
                              values=values if active else []))
        response = self.runtime.dispatch(dict(op="snapshot", session="test",
                                              request_id=self.runtime.request_id+1, devices=items))
        self.assertIn("devices", response)
        self.link.to_r()
        return response

    def sdo(self, i, index, fmt, value=None, sub=0):
        request = dict(slave_index=i, index=index, subindex=sub, op="read")
        if value is not None:
            request.update(op="write", data=struct.pack("<"+fmt, value).hex(), rx_sequence=self.seq)
            self.assertEqual(dispatch_request(self.runtime, request), {})
            request["op"] = "read"
        result = dispatch_request(self.runtime, request)
        return struct.unpack("<"+fmt, bytes.fromhex(result["data"]))[0]

    def publish(self, *rows):
        peer = self.link.r
        self.assertTrue(peer.publish(peer.session, rows, peer.latest.step, 20))
        peer.cycle()
        self.link.to_c()


class DriveContractTests(DriveFixture, unittest.TestCase):
    def test_all_ports_both_units_and_signed_values(self):
        # Different numbers on every physical input reveal transposed fields.
        for i in range(2):
            for idx, sub, fmt, val in (
                (0x6060,0,"b",-3), (0x605A,0,"h",2), (0x607A,0,"i",-750000),
                (0x60FF,0,"i",-123), (0x6081,0,"I",234), (0x6083,0,"I",345),
                (0x6084,0,"I",456), (0x6085,0,"I",567), (0x607D,1,"i",-876000),
                (0x607D,2,"i",987000), (0x607F,0,"I",789), (0x2183,12,"f",-.625),
                (0x6067,0,"I",65), (0x6068,0,"H",87),
                (0x2186,2,"f",.125), (0x2186,5,"f",.25)):
                self.assertEqual(self.sdo(i, idx, fmt, val, sub), val)
        self.send(0x901f, 0x182f)
        gains = (1., math.pi/180)
        for row, word, scale in zip(self.link.r.latest.rows, (0x901f, 0x182f), gains, strict=True):
            self.assertEqual(row[:3], (word, -3, 2))
            expected = (-.75, -.123, .234, .345, .456, .567, -.876, .987, .789,
                        .625, .000065, .087, .125, .25)
            for j, (actual, value) in enumerate(zip(row[3:], expected, strict=True)):
                self.assertAlmostEqual(actual, value if j == 11 else value * scale)
        self.publish((0x8127,-3,-.345678,-.123), (0x1427,6,math.radians(42),math.radians(-3)))
        feedback = self.send()["devices"]
        for i, expected in enumerate(((0x8127,-3,-345678,-123), (0x1427,6,42000000,-3000))):
            tx = {entry["index"]: bytes.fromhex(entry["data"]) for entry in feedback[i]["values"]}
            for (idx,fmt), val in zip(((0x6041,"H"),(0x6061,"b"),(0x6064,"i"),(0x606C,"i")),
                                      expected, strict=True):
                self.assertEqual(self.sdo(i,idx,fmt), val)
                self.assertEqual(struct.unpack("<"+fmt,tx[idx])[0], val)

    def test_pdo_sdo_order_and_status_passthrough(self):
        def pdo(velocity):
            return [dict(index=0x6081, subindex=0, data=struct.pack("<I", velocity).hex())]
        self.send(extra=pdo(123))
        self.assertAlmostEqual(self.link.r.latest.rows[0][5], .123)
        self.sdo(0, 0x6081, "I", 456)
        self.send(extra=pdo(123), same=True)
        self.assertAlmostEqual(self.link.r.latest.rows[0][5], .456)
        for sw in (0x8427, 0x0427, 0x0027, 0x1027, 0x2027, 0x2427, 0x9427, 0x1427):
            self.publish((sw,6,0.,0.), (0x1027,1,0.,0.))
            self.send(extra=pdo(789))
            self.assertEqual(self.sdo(0,0x6041,"H"), sw)
            self.assertEqual(self.sdo(1,0x6041,"H"), 0x1027)
            self.assertAlmostEqual(self.link.r.latest.rows[0][5], .789)

    def test_b7_timing_is_per_axis_and_preserves_od_and_other_bits(self):
        def check(ns, x, r, expected):
            self.now = ns
            self.send(x, r)
            self.assertEqual([row[0] for row in self.link.r.latest.rows], expected)
            self.assertEqual(self.sdo(0,0x6040,"H"), x)
            self.assertEqual(self.sdo(1,0x6040,"H"), r)
        check(0, 0x80, 0, [0, 0])  # first sample High is not a rising edge
        check(1, 0, 0, [0, 0])
        check(2, 0x80, 0, [0x80, 0])
        check(40_000_002, 0x0006, 0x80, [0x86, 0x80])
        check(99_999_999, 0x009f, 0, [0x9f, 0x80])  # overlap cannot prolong High
        check(100_000_002, 0x001f, 0, [0x1f, 0x80])
        check(140_000_002, 0, 0, [0, 0])
        check(200_000_001, 0x80, 0, [0, 0])  # one ns before OFF completes
        check(200_000_002, 0x80, 0, [0, 0])
        check(220_000_002, 0, 0, [0, 0])
        check(240_000_002, 0x80, 0x80, [0x80, 0x80])
        check(450_000_002, 0x80, 0x80, [0, 0])  # first Low after a long IPC gap
        check(451_000_002, 0, 0x80, [0, 0])
        check(549_000_002, 0x80, 0x80, [0, 0])
        check(800_000_002, 0x80, 0x80, [0, 0])  # no pending edge or auto-repeat

    def test_b7_deactivation_and_restart_during_pulse(self):
        self.send()
        self.send(128,128)
        self.send(128,0,inactive=True)
        self.assertEqual([row[0] for row in self.link.r.latest.rows], [0,128])
        self.send(128,0)
        self.assertEqual([row[0] for row in self.link.r.latest.rows], [0,128])
        self.send()
        self.send(128)
        self.assertEqual(self.link.r.latest.rows[0][0], 128)
        self.link.advance(500)
        self.send(128)
        self.assertTrue(self.runtime.comm_fault)
        self.assertFalse(any(d.reset.high for d in self.runtime.drives.values()))
        self.link.advance(1000)
        self.link.to_r()
        self.link.to_c()
        self.link.initial()
        self.send()
        self.link.start()
        self.send()
        self.send(128,128)
        self.assertEqual([row[0] for row in self.link.r.latest.rows], [0,0])
        self.assertEqual(self.sdo(0,0x6041,"H") & 0x6f, 8)
