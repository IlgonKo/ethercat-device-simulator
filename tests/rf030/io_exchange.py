"""RF-030 offline EtherCAT master, real DTC and four remote FMUs."""
import unittest

from device_profile_runtime.communication import Command, Status
from device_profile_runtime.communication.wire import Frame, Kind
from device_profile_runtime.runtime import Runtime
from tests.dtc.io_peer import TwoStations
from tests.dtc.test_dtc_frames import BINARY, wait_for


class RealModels(TwoStations):
    def create_runtime(self, config, store):
        # Supply only the target Step until RF-031. Use the regular IPC and UDP
        # loops even while holding the target fixed for an exact sample.
        self.goal = 0
        return Runtime(config, store, target_step=lambda image: self.goal)

    def ready(self):
        return self.runtime.request_id > 2

    def start_models(self):
        client = self.runtime.client
        wait_for(lambda: client.state == 'ACTIVE', timeout=5)
        client.request(Command.INITIALIZE)
        wait_for(lambda: client.prepared, timeout=5)
        client.request(Command.START)
        wait_for(lambda: client.clock_enabled)
        self.sent = None
        send = client.send

        def observe(peer, raw):
            frame = Frame.decode(raw)
            if frame.kind == Kind.MODEL_INPUTS:
                _, self.sent = client.inputs.unpack(frame)
            send(peer, raw)

        with client.lock:
            client.send = observe

    def inputs(self, a, b, x, y):
        # DO bit 7 is unbound. Check the actual wire rows including 00 and 11.
        self.write_station(0, a | 128, x)
        self.write_station(1, b | 128, y)
        self.expect_inputs(a, b, x, y)

    def expect_inputs(self, a, b, x, y):
        expected = ((a & 1, b & 1), (b >> 1, a >> 1), (x,), (y,))
        try:
            wait_for(lambda: self.sent == expected)
        except AssertionError:
            self.assertEqual(self.sent, expected)
            raise

    def advance(self, steps):
        c = self.runtime.client
        self.goal += steps
        wait_for(lambda: self.runtime.comm_fault or c.latest.step == self.goal, timeout=5)
        self.assertFalse(self.runtime.comm_fault, self.runtime.diagnostics)
        self.assertEqual(c.latest.status, Status.RUNNING)
        self.assertEqual(c.latest.step, self.goal)
        return c.latest.rows

    def feedback(self, a, b, x, y):
        expected = ((a, 0, y, 0, 0), (b, x, 0, 0, 0))
        try:
            wait_for(lambda: self.read_stations() == expected)
        except AssertionError:
            self.assertEqual(self.read_stations(), expected, f'Step {self.goal}')
            raise

    def test_four_fmus(self):
        self.start_models()
        self.inputs(0, 0, 0, 0)
        self.advance(1)
        self.feedback(2, 1, 0, 0)
        old = 0, 0
        for pair in ((-32768, 32767), (123, -456), (0, 0)):
            self.inputs(0, 0, *pair)
            for tick in range(1, 9):
                rows = self.advance(1)
                wanted = old if tick < 8 else pair
                self.assertEqual(tuple(row[0] for row in rows[2:]), wanted)
                self.feedback(2, 1, *wanted)
            old = pair
        print('Analog feedback reached each new pair on Step 8 (16 ms)')

        self.inputs(1, 2, 123, -456)  # both extend
        self.advance(500)
        self.feedback(1, 2, 123, -456)
        self.inputs(3, 3, 123, -456)  # both coils on, spool holds
        self.advance(8)
        self.feedback(1, 2, 123, -456)
        self.inputs(3, 0, 123, -456)  # extend only cylinder0
        self.advance(500)
        self.feedback(3, 0, 123, -456)
        self.inputs(1, 2, 123, -456)
        self.advance(500)
        self.feedback(1, 2, 123, -456)

        self.peer.state(0, 4)
        self.expect_inputs(0, 2, 0, -456)
        self.advance(8)
        self.feedback(1, 2, 0, -456)
        self.write_station(0, 3, 7000)
        self.peer.state(0, 8)
        self.write_station(1, 3, 321)  # only io1 may command a motion
        self.expect_inputs(0, 3, 0, 321)
        self.advance(500)
        self.feedback(0, 3, 0, 321)
        self.assertFalse(self.runtime.profiles[0].active)
        self.inputs(2, 1, -1700, 2300)  # fresh RxPDO, both retract
        self.advance(500)
        self.feedback(2, 1, -1700, 2300)
        self.assertTrue(all(p.active for p in self.runtime.profiles))
        for i in (0, 1):
            self.assertEqual(self.peer.sdo(i, 0x1001, 0), b'\0')
        self.assertEqual(self.runtime.discarded, 0)
        self.assertFalse(self.runtime.diagnostics)
        print(f'2 CPX stations, 4 FMUs, Step={self.goal}, '
              f'IPC={self.runtime.request_id}, discarded={self.runtime.discarded}')


if __name__ == '__main__':
    if not BINARY.is_file():
        raise SystemExit('RF-030 requires the DTC Slave binary')
    unittest.main(verbosity=2)
