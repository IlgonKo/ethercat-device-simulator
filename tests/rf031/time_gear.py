"""Production clock with offline EtherCAT, UDP, v2 drive + four I/O FMUs."""
from contextlib import contextmanager
from pathlib import Path
import struct
import tempfile
import time

from device_profile_runtime.communication.wire import Frame, Kind
from device_profile_runtime.devices import ProfileStore
from device_profile_runtime.runtime import Runtime
from device_profile_runtime.simulation_time.manager import State
from tests.dtc.io_peer import RX, TX
from tests.dtc.test_dtc_frames import SlaveFixture, wait_for

AXIS = struct.Struct('<Hibi')
OUT, IN = 0x10000, 0x20000
HOLD = Path('/control/hold')


class Lab(SlaveFixture):
    example = Path('/config/dtc.env')

    def create_runtime(self, config, store):
        return Runtime(config, self.enterContext(ProfileStore(self.state)), benchmark=self.manual)

    def ready(self):
        return self.runtime.request_id > 2

    def read(self, sub, device=0):
        return int.from_bytes(self.peer.sdo(device, 0x5f00, sub), 'little')

    def apply(self, ratio, device=1):
        self.peer.sdo(device, 0x5f00, 1, struct.pack('<I', ratio))
        wait_for(lambda: self.read(5) == 4 and self.read(2, 2) == ratio)
        assert self.read(1) == ratio

    def setup_bus(self):
        self.peer.rx = (0x60400010, 0x607A0020, 0x60600008, 0x60FF0020)
        self.peer.tx = (0x60410010, 0x60640020, 0x60610008, 0x606C0020)
        self.peer.configure(0, OUT, IN)
        for i in range(2):
            self.peer.configure(i+1, OUT+AXIS.size+i*RX.size, IN+AXIS.size+i*TX.size,
                                (RX.size, TX.size))
        self.cw, self.mode, self.target = 0, 1, 0
        self.bits, self.analog = (0, 0), 0
        self.frames = 0

    def cycle(self):
        data = (AXIS.pack(self.cw, self.target, self.mode, 0)
                + RX.pack(self.bits[0], self.analog, 0, 0, 0, 15)
                + RX.pack(self.bits[1], 0, -self.analog, 0, 0, 15))
        (_, w), (tx, r) = self.peer.exchange((11, OUT, data), (10, IN, bytes(AXIS.size+2*TX.size)))
        assert (w, r) == (3, 3), (w, r)
        self.frames += 1
        self.sw, self.ap, self.display, self.velocity = AXIS.unpack_from(tx)
        self.io = tuple(TX.iter_unpack(tx[AXIS.size:]))

    def until(self, condition, seconds=4):
        end = time.monotonic() + seconds
        while True:
            self.cycle()
            if condition():
                return
            if time.monotonic() >= end:
                raise AssertionError((hex(self.sw), self.ap, self.display, self.velocity,
                                      self.io, self.runtime.time.failure, self.read(5)))
            time.sleep(.003)

    def motion(self):
        self.peer.sdo(0, 0x6081, 0, struct.pack('<I', 40))
        self.apply(200)
        pulses = []
        c = self.runtime.client
        send = c.send

        def observe(peer, raw):
            frame = Frame.decode(raw)
            if frame.kind == Kind.MODEL_INPUTS:
                _, rows = c.inputs.unpack(frame)
                if bool(rows[0][0] & 128) != bool(len(pulses) % 2):
                    pulses.append(time.monotonic())
            send(peer, raw)

        with c.lock:
            c.send = observe
        self.cw = 128
        self.until(lambda: len(pulses) == 1)
        self.cw = 0
        self.until(lambda: len(pulses) == 2)
        with c.lock:
            c.send = send
        width = pulses[1] - pulses[0]
        assert .098 < width < .18, width
        for self.cw, sw in ((6, 33), (7, 35), (15, 39)):
            self.until(lambda: self.sw & 0x6f == sw and self.display == 1)
        self.mode = 6
        self.until(lambda: self.display == 6 and self.sw & 0x3400 == 0x400)
        self.cw = 31
        start = time.monotonic()
        self.until(lambda: self.sw & 0x3400 == 0x1400)
        home = time.monotonic() - start
        assert .035 <= home < .1 and self.sw & 0x8000
        print(f'2x B7={width*1000:.1f} ms, Homing={home*1000:.1f} ms')
        self.cw = 15
        for _ in range(6):
            self.cycle()
            time.sleep(.004)
        self.mode = 1
        self.until(lambda: self.display == 1 and not self.sw & 0x1000)

    def pp(self, target, change=False):
        self.target, self.cw = target, 63
        started = time.monotonic()
        self.until(lambda: self.sw & 0x1000)
        self.cw = 15
        if change:
            self.until(lambda: self.velocity != 0 and self.ap > 500)
            self.apply(200, 2)
            assert self.ap < target
        self.until(lambda: self.sw & 0x1500 == 0x400 and self.ap == target and not self.velocity)
        assert int.from_bytes(self.peer.sdo(0, 0x6081, 0), 'little') == 40
        return time.monotonic() - started

    def rates(self):
        m = self.runtime.time
        cap = self.read(3)
        assert cap >= 200, f'2x unavailable, measured upper bound={cap}'
        print(f'Automatic benchmark {m.measurement.elapsed_us} us, upper bound={cap/100:.1f}x')
        self.motion()
        samples = []
        for i, ratio in enumerate((50, 100, 200)):
            self.apply(ratio, i)
            time.sleep(1.15)
            achieved = self.read(4, 1)
            assert abs(achieved - ratio) <= 6, (ratio, achieved)
            pp = self.pp((i+1)*10000)
            self.bits = (1, 2) if i != 1 else (2, 1)
            self.analog = 100 + i
            started = time.monotonic()
            self.until(lambda: (self.io[0][2], self.io[1][1]) == (-self.analog, self.analog))
            analog = time.monotonic() - started
            self.until(lambda: (self.io[0][0], self.io[1][0]) == self.bits)
            cylinder = time.monotonic() - started
            print(f'OD={ratio} achieved={achieved} PP={pp:.3f}s cylinders={cylinder:.3f}s '
                  f'analog observed={analog*1000:.1f}ms')
            samples.append((pp, cylinder))
        for values in zip(*samples):
            assert values[0] > values[1] > values[2], values
        self.apply(50)
        pp = self.pp(40000, True)
        assert pp < samples[0][0] and self.read(2) == 200
        print(f'PP 0.5x to 2x at speed, position={self.ap}, elapsed={pp:.3f}s')
        self.apply(cap)
        time.sleep(1.2)
        achieved = self.read(4)
        print('At upper bound, achieved OD', achieved)
        assert abs(achieved - cap) <= cap * .10, (achieved, cap)
        assert self.read(5) == State.RUNNING and not m.failure
        self.apply(50)

    def delay(self):
        m, c = self.runtime.time, self.runtime.client
        self.apply(100)
        for _ in range(2):
            self.until(lambda: m.clock.target - c.latest.step <= 10)
            HOLD.touch()
            self.until(lambda: m.performance.warning_since is not None)
            HOLD.unlink()
            self.until(lambda: m.performance.warning_since is None)
            assert not m.failure
        self.until(lambda: m.clock.target - c.latest.step <= 10)
        HOLD.touch()
        self.until(lambda: m.performance.warning_since is not None)
        start = time.monotonic()
        wd = c.seen_wd
        self.until(lambda: self.sw & 8)
        elapsed = time.monotonic() - start
        assert .97 < elapsed < 1.15 and wd != c.seen_wd
        assert m.failure == 'MODEL_EXECUTION_LAG' and not self.runtime.comm_fault
        frozen = m.clock.target
        HOLD.unlink()
        # RF-032 withdraws the unexecuted backlog without clearing the fault.
        self.until(lambda: c.latest.status.name == 'READY')
        retained = c.latest.step
        assert retained < frozen
        time.sleep(.05)
        assert c.latest.step == retained and not c.clock_enabled
        assert all(self.read(5, i) == State.FAULT for i in range(3))
        assert all(self.peer.sdo(i, 0x1001, 0) == bytes(1) for i in (1, 2))
        with self.assertRaises(ValueError):
            self.apply(50)
        assert self.read(2) == 100 and m.clock.target == frozen and self.sw & 8
        print(f'Lag fault after {elapsed:.3f}s warning, target held={frozen}, '
              f'WKC=3/3 write and 3/3 read, {self.frames} exchanges')


@contextmanager
def session(state, manual=False):
    lab = Lab()
    lab.state, lab.manual = state, manual
    try:
        lab.setUp()
        m = lab.runtime.time
        wait_for(lambda: m.state in (State.READY if manual else State.RUNNING, State.FAULT), 9)
        assert not m.failure, m.failure
        lab.setup_bus()
        yield lab
    finally:
        if not lab.doCleanups():
            raise AssertionError('Lab cleanup failed')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as state:
        with session(state) as lab:
            lab.rates()
            cap = lab.read(3)
        with session(state) as lab:
            assert lab.runtime.time.cached and lab.read(3, 2) == cap
            assert lab.read(1) == lab.read(2) == 100
            print('Restart reused benchmark and restored 1x')
            lab.delay()
        with session(state, manual=True) as lab:
            time.sleep(.2)
            assert lab.read(5) == State.READY and not lab.runtime.client.clock_enabled
            assert lab.runtime.client.latest.step == lab.runtime.client.latest.execution_us == 0
            print('Forced benchmark held READY at step 0')
            cap = lab.read(3)
        with session(state) as lab:
            assert lab.runtime.time.cached and lab.read(3) == cap
            print('Manual result reused on ordinary startup')
