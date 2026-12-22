"""Real socketpair -> KickCAT -> UDS -> DTC -> loopback UDP, no NIC."""
from dataclasses import replace
import socket
import struct
import time

from device_profile_runtime.communication import Command
from device_profile_runtime.runtime import Runtime
from fmu_runtime_emulator.communication.runtime import Runtime as External
from .test_dtc_frames import SlaveFixture, wait_for


class UDPTests(SlaveFixture):
    def create_runtime(self, config, store):
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as temp:
            temp.bind(('127.0.0.1',0))
            self.addr=temp.getsockname()
        config=replace(config,peer=self.addr,transport=dict(retry_ms=60))
        self.host=External(config.interfaces,71)
        self.addCleanup(self.host.close)
        return Runtime(config,store,target_step=lambda latest: latest.step+1)

    def ready(self):
        return self.runtime.request_id>2

    def test_late_host_feedback_and_timeout(self):
        p,r,h=self.peer,self.runtime,self.host
        c=r.client
        p.configure(0,0x10000,0x20000)
        p.configure(3,0x10006,0x20006,(1,1))
        def sw():
            return int.from_bytes(p.sdo(0,0x6041,0),'little')
        def read():
            return struct.unpack('<HiB',p.command(10,0x20000,bytes(7),2))
        def write(cw):
            p.command(11,0x10000,struct.pack('<HiB',cw,42000,1),2)
        write(15)
        self.assertEqual(sw(),0x40)
        p.sdo(0,0x6081,0,bytes.fromhex('37000000'))
        self.assertEqual(p.sdo(0,0x6081,0),bytes.fromhex('37000000'))
        self.assertEqual(r.sent,0)
        h.open(self.addr)
        wait_for(lambda:c.state=='READY')
        self.assertEqual(r.sent,0)
        initial=((0x40,1,.001,0.),)*3+((0,1),(0,0))
        self.assertTrue(h.publish(h.session,initial,0,0))
        self.assertTrue(h.cycle())
        wait_for(lambda:h.seen_wd>=2)
        wait_for(lambda:read()==(0x40,1000,2))
        self.assertIsNone(h.latest)
        self.assertFalse(c.clock_enabled)
        write(6)
        # Only this test explicitly invokes initialization and START.
        c.request(Command.INITIALIZE)
        wait_for(lambda:h.job is not None)
        self.assertTrue(h.finish(h.job,initial_rows=initial))
        wait_for(lambda:c.prepared)
        c.request(Command.START)
        # A command packet with target Step 0 can cross the START response.
        # Wait for the first requested Step before publishing its result.
        wait_for(lambda:c.clock_enabled and h.latest and h.latest.step==1
                 and h.latest.rows[0][0]==6)
        self.assertEqual(h.latest.rows[3],(1,0))
        self.assertAlmostEqual(h.latest.rows[0][3],.042)
        self.assertAlmostEqual(h.latest.rows[0][5],.055)
        final=((0x9527,1,.025,.001),)*3+((1,0),(0,0))
        self.assertTrue(h.publish(h.session,final,1,500))
        h.cycle()
        wait_for(lambda:read()==(0x9527,25000,1))
        count=r.sent
        # Hold UDP output. IPC continues, with no new model step required.
        for i in range(10):
            self.assertEqual(read(),(0x9527,25000,1))
            time.sleep(.001)
        self.assertGreater(r.sent,count)
        h.close()
        wait_for(lambda:r.comm_fault)
        wait_for(lambda:read()==(0x8108,25000,1))
        self.assertEqual(sw(),0x8108)
        self.assertEqual(p.sdo(0,0x6081,0),bytes.fromhex('37000000'))
        self.assertEqual(p.read(0,0x130)[0]&31,8)
        write(128)
        self.assertEqual(sw(),0x8108)
        self.assertIsNone(self.slave.poll())

    def test_model_error_does_not_create_cpx_error(self):
        p, r, h = self.peer, self.runtime, self.host
        c = r.client
        p.configure(3, 0x10000, 0x20000, (1, 1))
        self.assertEqual(p.sdo(3, 0x1001, 0), b'\0')
        h.open(self.addr)
        wait_for(lambda: c.state == 'READY')
        initial = ((0x40, 1, 0., 0.),)*3 + ((0, 1), (0, 1))
        self.assertTrue(h.publish(h.session, initial, 0, 0))
        self.assertTrue(h.cycle())
        wait_for(lambda: c.state == 'ACTIVE')
        c.request(Command.INITIALIZE)
        wait_for(lambda: h.job is not None)
        self.assertTrue(h.finish(h.job, initial_rows=initial))
        wait_for(lambda: c.prepared)
        c.request(Command.START)
        wait_for(lambda: c.clock_enabled and h.latest and h.latest.step == 1)
        feedback = initial[:3] + ((1, 0), (0, 1))
        self.assertTrue(h.publish(h.session, feedback, 1, 500))
        self.assertTrue(h.cycle())
        wait_for(lambda: p.command(10, 0x20000, bytes(1)) == b'\x09')
        self.assertTrue(h.fail(h.session, 42))
        wait_for(lambda: r.model_fault)
        self.assertFalse(r.comm_fault)
        self.assertEqual(c.latest.error, 42)
        self.assertEqual(p.sdo(3, 0x1001, 0), b'\0')
        self.assertEqual(p.read(3, 0x130)[0] & 31, 8)
        self.assertEqual(p.command(10, 0x20000, bytes(1)), b'\x09')
