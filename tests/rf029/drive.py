"""Offline master and RF-031 stand-in for the RF-029 two-container test."""
from contextlib import ExitStack
from dataclasses import dataclass
import os
from pathlib import Path
import socket
import struct
import subprocess
import tempfile
import threading
import time
from typing import NamedTuple

from device_profile_runtime.communication import Command, Status
from device_profile_runtime.communication.wire import Frame, Kind
from device_profile_runtime.configuration import parse
from device_profile_runtime.devices import ProfileStore
from device_profile_runtime.runtime import Runtime
from functional_model.ipc.server import serve
from frame_peer import FramePeer


class Master(FramePeer):
    rx = (0x60400010, 0x607A0020, 0x60600008, 0x60FF0020)
    tx = (0x60410010, 0x60640020, 0x60610008, 0x606C0020)


PDO = struct.Struct("<Hibi")
NAMES = ("x", "r", "c", "probe")
RX, TX = 0x10000, 0x20000


@dataclass
class Request:
    cw: int = 0
    target: int = 0
    mode: int = 1
    velocity: int = 0


class Feedback(NamedTuple):
    sw: int
    position: int
    mode: int
    velocity: int


def wait(condition, description, timeout=5):
    deadline = time.monotonic() + timeout
    while not condition():
        if time.monotonic() >= deadline:
            raise AssertionError(f"timeout: {description}")
        time.sleep(.002)


class Bench:
    def target_step(self, image):
        if not self.runtime.client.clock_enabled:
            return image.step
        if self.origin is None:
            self.origin = time.monotonic_ns()
        return (time.monotonic_ns() - self.origin) // 2_000_000

    def sample_clock(self):
        self.now = time.monotonic_ns()
        return self.now

    def observe(self, peer, raw):
        frame = Frame.decode(raw)
        if frame.kind == Kind.MODEL_INPUTS:
            _, rows = self.client.inputs.unpack(frame)
            for edges, row in zip(self.pulses, rows, strict=True):
                if bool(row[0] & 128) != bool(len(edges) % 2):
                    edges.append(self.now)
        self.send(peer, raw)

    def __init__(self, stack):
        root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        env = dict(KICKCAT_INTERFACE="offline", DEVICE_SIMULATOR_STATE_DIR=str(root),
                   DEVICE_SIMULATOR_BUS=",".join(f"{i}:axis:cia402-drive" for i in range(4)),
                   DEVICE_SIMULATOR_AXIS_NAMES=",".join(f"{i}:{n}" for i, n in enumerate(NAMES)),
                   DEVICE_SIMULATOR_AXIS_MODES="0:linear,1:rotary,2:linear,3:linear",
                   DEVICE_SIMULATOR_MODEL_HOST="127.0.0.1", DEVICE_SIMULATOR_MODEL_PORT="17027",
                   DEVICE_SIMULATOR_MODEL_RETRY_INTERVAL_MS="100")
        self.origin = None
        self.commands = [Request() for _ in NAMES]
        self.frames = 0
        self.runtime = Runtime(parse(env, root), stack.enter_context(ProfileStore(root)),
                               target_step=self.target_step, clock_ns=self.sample_clock)
        stack.callback(self.runtime.close)
        self.runtime.generate(root)
        rpc = root / "rpc"
        thread = threading.Thread(target=serve, args=(self.runtime, rpc), daemon=True)
        thread.start()
        stack.callback(thread.join, 2)
        wait(rpc.exists, "UDS")
        master, slave = socket.socketpair(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        stack.enter_context(master)
        self.master = Master(master)
        with slave:
            self.process = subprocess.Popen(
                ["/opt/dtc/bin/cmmt_simulator", "--offline", root/"cmmt.json", root/"contract.json", rpc],
                stdin=slave, env=dict(os.environ, DEVICE_SIMULATOR_STATE_DIR=str(root)))
        stack.callback(self.stop)
        self.client = c = self.runtime.client
        wait(lambda: c.state == "ACTIVE", "first external feedback")
        for i, speed in enumerate((40, 60000, 40, 40)):
            self.master.configure(i, RX+i*PDO.size, TX+i*PDO.size)
            self.master.sdo(i, 0x6081, 0, struct.pack("<I", speed))
            assert self.master.read(i, 0x130)[0] & 31 == 8
        self.exchange()
        with c.lock:
            self.pulses = [[] for _ in NAMES]
            self.send, c.send = c.send, self.observe
        c.request(Command.INITIALIZE)
        wait(lambda: c.prepared, "INITIALIZE")
        c.request(Command.START)
        wait(lambda: c.clock_enabled and c.latest.step > 0, "START")
        self.cycle()
        print("RUNNING: 4 virtual axes, 2 ms cumulative clock, offline EtherCAT")

    def stop(self):
        self.process.terminate()
        if self.process.wait(timeout=3) != 0:
            raise RuntimeError("Slave shutdown failed")

    def exchange(self):
        payload = b"".join(PDO.pack(d.cw, d.target, d.mode, d.velocity) for d in self.commands)
        (_, w), (data, r) = self.master.exchange((11, RX, payload), (10, TX, bytes(len(payload))))
        if (w, r) != (4, 4):
            raise AssertionError(f"WKC write/read {w}/{r}")
        self.frames += 1
        self.feedback = tuple(Feedback(*values) for values in PDO.iter_unpack(data))

    def cycle(self):
        time.sleep(.004)
        self.exchange()
        if self.runtime.comm_fault or self.client.latest.status != Status.RUNNING:
            raise AssertionError(f"host failed: {self.runtime.diagnostics}")

    def until(self, i, predicate, timeout=2):
        deadline = time.monotonic() + timeout
        while True:
            self.cycle()
            row = self.feedback[i]
            if predicate(row):
                return row
            if time.monotonic() > deadline:
                raise AssertionError(f"timeout {NAMES[i]} {self.commands[i]} -> {row}")

    def same_sw(self, i):
        sw, = struct.unpack("<H", self.master.sdo(i, 0x6041, 0))
        assert sw == self.feedback[i].sw, (i, sw, self.feedback[i])

    def enable(self, i):
        d = self.commands[i]
        d.target = d.velocity = 0
        for d.cw, state in ((6, 33), (7, 35), (15, 39)):
            self.until(i, lambda f: f.sw & 0x6f == state and f.mode == d.mode)


def home(b, i, *, delayed=False):
    """Use TD-061 when mounted. The standalone run drives the same PDO contract."""
    d = b.commands[i]
    original = d.mode
    initial = b.feedback[i]
    ctrl = None
    if os.getenv("RF029_TD061"):
        from td061 import Home
        ctrl = Home(initial)
    else:
        d.cw, d.mode = 15, 6
        b.until(i, lambda f: f.mode == 6 and f.sw & 0x3400 == 0x400)
        d.cw = 31
    deadline = time.monotonic() + 3
    started = completed = None
    released = 0
    while time.monotonic() < deadline:
        if ctrl:
            d.cw, d.mode = ctrl.command()
        if d.mode == 6 and d.cw & 16:
            assert not released
            if started is None:
                started = time.monotonic()
        elif started is not None:
            assert completed is not None, "B4 released before new Homing feedback"
            if d.mode == 6:
                released += 1
            else:
                assert d.mode == original and released >= 2
        b.cycle()
        row = b.feedback[i]
        assert not row.sw & 8
        if completed and d.cw & 16:
            assert row.mode == 6 and row.sw & 0x3400 == 0x1400, "restart with B4 held"
        if started and not completed:
            assert row.mode == 6 and not row.sw & 0x2000
            if delayed:
                assert row.sw & 0x8000 and not row.sw & 0x100, row
            if row.sw & 0x3400 == 0x1400:
                completed = time.monotonic()
                assert row.position == 0
                if delayed:
                    assert completed - started >= .120
                b.same_sw(i)
            elif delayed:
                assert row.position == initial.position and row.sw & 0x3400 == 0x400
        if ctrl:
            result = ctrl.consume(row)
            if result is None:
                continue
            assert result == "complete", result
        elif completed is None or time.monotonic() - started < .06:
            continue
        elif released < 2:
            d.cw = 15
            continue
        elif d.mode != original or row.mode != original:
            d.mode = original
            continue
        assert released >= 2 and row.mode == original and row.position == 0
        restore_ms = (time.monotonic() - completed)*1000
        if not delayed and i in (0, 1) and original in (1, 3):
            assert restore_ms >= 175, f"early mode restore after {restore_ms:.1f} ms"
        print(f"{NAMES[i]} home: {initial.position} -> 0, {(completed-started)*1000:.1f} ms, "
              f"restored mode {row.mode} in {restore_ms:.1f} ms, delayed={delayed}")
        return
    raise AssertionError(f"Homing timeout {i} {d} {b.feedback[i]}")


def mode(b, i, code):
    d = b.commands[i]
    d.mode, d.cw, d.velocity = code, 15, 0
    b.until(i, lambda f: f.mode == code and f.sw & 0x6f == 39 and not f.sw & 0x1100)


def position(b, i, target):
    mode(b, i, 1)
    d = b.commands[i]
    d.target, d.cw = target, 63
    b.until(i, lambda f: f.sw & 0x1000)
    d.cw = 15
    b.until(i, lambda f: f.sw & 0x1500 == 0x400 and f.position == target and not f.velocity)
    b.same_sw(i)


def speed_modes(b, i):
    d = b.commands[i]
    raw = 10 if i == 0 else 10000
    mode(b, i, 3)
    d.velocity = -raw
    b.until(i, lambda f: f.velocity == -raw and f.sw & 0x100)
    d.cw = 0x10f  # Halt, with the previous velocity still in the PDO
    b.until(i, lambda f: not f.velocity and not f.sw & 0x100)
    d.cw = 15
    for _ in range(6):
        b.cycle()
        assert not b.feedback[i].velocity
    mode(b, i, -3)
    for d.cw, speed in ((0x81f, raw), (0x101f, 2*raw), (0x102f, -2*raw)):
        b.until(i, lambda f: f.velocity == speed and f.sw & 0x100)
    d.cw = 15
    b.until(i, lambda f: not f.velocity and not f.sw & 0x100)
    d.cw = 0x81f
    b.until(i, lambda f: f.velocity == raw)
    d.cw = 7
    b.until(i, lambda f: f.sw & 0x6f == 35 and not f.velocity)
    d.cw = 15
    b.until(i, lambda f: f.sw & 0x6f == 39 and not f.velocity)
    d.cw = 0x81f
    b.until(i, lambda f: f.velocity == raw)
    d.cw = 2  # Quick Stop option 2
    b.until(i, lambda f: f.sw & 0x6f == 64 and not f.velocity)
    d.mode = 1
    b.enable(i)
    print(f"{NAMES[i]}: PV, Halt, Jog low/high/reverse, Disable, Quick Stop OK")


def drive_cases(b):
    for i in (0, 1):
        # Interrupt a real 50-step Homing with Halt, then rearm.
        mode(b, i, 6)
        d = b.commands[i]
        d.cw = 31
        b.until(i, lambda f: f.sw & 0x100 and not f.sw & 0x3400)
        d.cw = 0x11f
        b.until(i, lambda f: f.sw & 0xb500 == 0x400)
        b.same_sw(i)
        mode(b, i, 3 if i else 1)
        home(b, i)
        # Immediately repeat from the restored public mode, with no PP move
        # or extra PDO cycle to mask a premature return from the first call.
        home(b, i, delayed=True)
        position(b, i, (2000, -3_000_000)[i])
        if i:
            mode(b, i, 3)
        home(b, i, delayed=True)
        position(b, i, (-1000, 2_000_000)[i])
        mode(b, i, 6)
        home(b, i, delayed=True)
        home(b, i, delayed=True)  # consecutive request in mode 6, without a position change
        speed_modes(b, i)
    home(b, 3)
    position(b, 3, 1000)
    home(b, 3)
    print("one-step probe and native delayed rehome complete")


def reset_cases(b):
    """The probe alone accepts test bit B14. Neither production FMU has that input."""
    i = NAMES.index("probe")
    d = b.commands[i]
    d.cw = 0x4000
    b.until(i, lambda f: f.sw & 8)
    d.cw = 0
    b.cycle()
    b.same_sw(i)
    # Both logical writes are acknowledged within one frame. Only the last
    # process image is sampled by IPC, so the intermediate B7 must disappear.
    offset = RX + i*PDO.size
    result = b.master.exchange(*[(11, offset, PDO.pack(word, 0, 1, 0)) for word in (128, 0)])
    assert [wkc for _, wkc in result] == [1, 1]
    start = time.monotonic()
    while time.monotonic() - start < .22:
        b.cycle()
        assert b.feedback[i].sw & 8
    assert not b.pulses[i], b.pulses[i]

    # A genuine retry clears once. Cause a new fault before the stretched
    # High ends. Remove the stimulus while keeping the master's B7 High.
    d.cw = 128
    b.until(i, lambda f: f.sw & 0x6f == 64)
    d.cw = 0x4080
    b.until(i, lambda f: f.sw & 8)
    assert len(b.pulses[i]) == 1
    d.cw = 128
    start = time.monotonic()
    while time.monotonic() - start < .23:
        b.cycle()
        assert b.feedback[i].sw & 8
    assert len(b.pulses[i]) == 2 and b.master.sdo(i, 0x6040, 0) == b"\x80\x00"
    d.cw = 0
    for _ in range(3):
        b.cycle()
    d.cw = 128
    b.cycle()
    b.cycle()
    d.cw = 0
    b.until(i, lambda f: f.sw & 0x6f == 64)
    b.until(i, lambda f: len(b.pulses[i]) == 4)
    assert b.master.sdo(i, 0x6040, 0) == bytes(2)
    stamps = b.pulses[i]
    widths = [(end-start)/1e6 for start, end in zip(stamps, stamps[1:])]
    # Packet observation occurs just after the runtime samples its clock.
    # Verify minimums at the adapter using the exact samples, without a tolerance.
    assert min(widths) >= 100, widths
    assert all(not events for events in b.pulses[:i])
    d.cw = 15
    for _ in range(6):
        b.cycle()
        assert b.feedback[i].sw & 0x6f == 64
    b.enable(i)
    assert b.feedback[i].position == 0
    print("probe: missed pulse, explicit retry, fault during High, no automatic "
          f"recovery, re-enable OK, B7 high/low/high ms {[round(t, 3) for t in widths]}")

    # Copley has a separate, native fault path. Its limited compatibility
    # does not authorize Jog and must not affect either F-KR axis.
    i = NAMES.index("c")
    position(b, i, 1500)
    d = b.commands[i]
    d.mode = -3
    b.until(i, lambda f: f.sw & 8)
    d.mode = 1
    for _ in range(5):
        b.cycle()
        assert b.feedback[i].sw & 8
    d.cw = 128
    b.until(i, lambda f: f.sw & 0x6f == 64)
    d.cw = 0
    b.until(i, lambda f: len(b.pulses[i]) == 2)
    b.enable(i)
    assert all(f.sw & 0x6f == 39 for f in b.feedback)
    print("Copley: PP, unsupported Jog fault, explicit reset and enable OK")


def stalled_release(b):
    """Reproduce a frozen completion across two actual TD-061 requests."""
    from td061 import Home
    i = 0
    mode(b, i, 6)
    home(b, i)
    d = b.commands[i]
    first = b.client.latest
    assert b.feedback[i].sw == 0x9427 and d.cw == 15
    ctrl = Home(b.feedback[i])
    then = time.monotonic()
    result = None
    start = None
    while time.monotonic() - then < .14:
        d.cw, d.mode = ctrl.command()
        b.cycle()
        row = b.feedback[i]
        assert row.sw == 0x9427 and row.mode == 6
        if d.cw & 16 and start is None:
            start = time.monotonic()
        result = ctrl.consume(row)
        if result:
            break
    after = b.client.latest
    print(f"repeat: {result=} after {(time.monotonic()-then)*1000:.1f} ms "
          f"Step={first.step}->{after.step}, target={b.client._last_target}, "
          f"sequence={first.sequence}->{after.sequence}, sw={row.sw:#06x} mode={row.mode}, "
          f"Start sent={start is not None}")
    assert after.step == first.step < b.client._last_target and after.sequence > first.sequence
    assert not b.client.stats["faults"] and not b.runtime.comm_fault
    if result == "complete":
        # Compare with a fresh request after a test master confirms readiness.
        # This does not alter the imported handler or either product.
        d.cw = 15
        ready = b.until(i, lambda f: f.mode == 6 and f.sw & 0x346f == 0x427)
        print(f"retry after B4 Low: {ready.sw=:#06x} mode={ready.mode}")
        home(b, i, delayed=True)
        raise AssertionError("TD-061 reported completion before the FMU processed the next Start")
    assert result is None


def main():
    with ExitStack() as stack:
        b = Bench(stack)
        for i in range(4):
            b.enable(i)
        if os.getenv("RF029_TD061"):
            from td061 import status_matrix
            status_matrix(Feedback)
        else:
            print("TD-061 not mounted, using standalone master only")
        if os.getenv("RF029_STALL_RELEASE"):
            stalled_release(b)
            return
        drive_cases(b)
        reset_cases(b)
        assert not b.runtime.discarded and not b.runtime.comm_fault
        assert not b.client.stats["faults"] and not b.client.stats["invalid"]
        print(f"PASS: {b.frames} frames, WKC 4/4 on LWR and LRD")


if __name__ == "__main__":
    main()
