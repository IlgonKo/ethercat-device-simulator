"""DTC side. tick() and receive() are driven by the UDP thread or a test clock."""
from dataclasses import dataclass
import secrets
import socket

from .udp import Endpoint, locked
from .wire import (
    VERSION, BENCHMARK, ERROR, MEASUREMENT, REQUEST, RESPONSE, Command,
    Image, Kind, Layout, Reject, Result, Status, read_name,
)


@dataclass(frozen=True)
class Reply:
    transaction_id: int
    command: Command
    result: Result
    data: bytes
    sequence: int


class Client(Endpoint):
    def __init__(self, models, *, retry_ms=1000, control_ms=250, **options):
        super().__init__(**options)
        if min(retry_ms, control_ms) <= 0:
            raise ValueError("invalid retry interval")
        models = tuple(models)
        self.inputs = Layout(models, False)
        self.outputs = Layout(models, True)
        self.retry_ms, self.control_ms = retry_ms, control_ms
        self.state = "DISCONNECTED"
        self._retry_at = None
        self._clear()

    def _clear(self):
        self.prepared = self.clock_enabled = False
        self.pending = self.reply = None
        self._tx = self._gate = 0
        self._first_sent = False
        self._last_target = 0
        self._withdraw_target = None

    @locked
    def connect(self, peer):
        if self.send is None or self.session:
            raise RuntimeError("open transport first or close current session")
        self.peer = socket.gethostbyname(peer[0]), peer[1]
        self._begin()

    def _begin(self):
        self._reset(secrets.randbits(64) or 1)
        self._clear()
        self.state = "INITIALIZING"
        self._hello()

    def _hello(self):
        self._retry_at = self.clock() + self.retry_ms
        self._emit(Kind.SESSION_REQ, self.inputs.request, len(self.inputs.slots))

    def _shutdown(self):
        self._reset()
        self._clear()
        self.state = "DISCONNECTED"
        self._retry_at = None

    def _fail(self, cause, retry=True):
        self._shutdown()
        self.state, self.fault = "FAULT", cause
        self.stats["faults"] += 1
        if retry:
            self._retry_at = self.clock() + self.retry_ms

    def _tick(self, now):
        if self.deadline is not None and now >= self.deadline:
            self._fail("WATCHDOG" if self._first_sent else "FIRST_OUTPUT")
        elif self._retry_at is not None and now >= self._retry_at:
            if self.state == "FAULT":
                self._begin()
            else:
                self._hello()
        elif self.pending and now >= self._resend_at:
            self._send_request()

    def _handle(self, addr, f):
        if addr != self.peer or not self.session or f.session != self.session:
            return
        if f.version != VERSION:
            if self.state == "INITIALIZING":
                self._fail("VERSION_MISMATCH", False)
            return
        if self.state == "INITIALIZING":
            if f.kind == Kind.SESSION_ESTABLISHED:
                self.state = "READY"
                self._retry_at = None
                self.deadline = self.clock() + self.initial_ms
            elif f.kind == Kind.SESSION_REJECTED:
                reason = Reject(ERROR.unpack_from(f.payload)[0])
                name, pos = ("", 3) if f.payload[2] == 0 else read_name(f.payload, 2)
                if pos != len(f.payload):
                    raise ValueError("reject payload")
                self._fail(reason.name + (":" + name if name else ""),
                           reason == Reject.SESSION_BUSY)
            return
        if f.kind == Kind.SIMULATION_CONTROL_RES and self.pending:
            self._response(f)
        if f.kind != Kind.MODEL_OUTPUTS or f.sequence <= self.last_seq:
            return
        (step, elapsed, sim, status, error), rows = self.outputs.unpack(f)
        status = Status(status)
        if not self._first_sent and f.wd:
            raise ValueError("unexpected initial watchdog")
        if self.state == "READY":
            self.state, self.fault, self.deadline = "ACTIVE", None, None
        if self._first_sent and f.wd != self.seen_wd:
            self.seen_wd = f.wd
            self.deadline = self.clock() + self.watchdog_ms
        if self.latest and sim != self.latest.simulation_id:
            self.clock_enabled = self.prepared = False
        self.last_seq = f.sequence
        self.latest = Image(f.session, f.sequence, f.wd, rows, step, elapsed,
                            sim, status, error)
        if status != Status.RUNNING:
            self.clock_enabled = False
        if status != Status.READY:
            self.prepared = False
        self._confirm()

    @locked
    def cycle(self, rows, target_step=0, *, withdraw=False):
        """Send the target, hold it with None, or withdraw pending work on failure."""
        self.tick()
        if self.state != "ACTIVE":
            return None
        if withdraw:
            # Retract the unexecuted target only while recovery is latched.
            # Do not wait for an ack or repeat a control command.
            if self._withdraw_target is None:
                self._withdraw_target = self.latest.step
            step = self._withdraw_target
        elif self.clock_enabled:
            if target_step is None:
                target_step = self._last_target
            if target_step < self._last_target:
                raise ValueError("target must not regress")
            step = target_step
        else:
            step = self.latest.step
        payload = self.inputs.pack((step,), rows)
        if self.clock_enabled and not withdraw:
            self._last_target = step
        self.wd = (self.wd + 1) & 0xffff
        if not self._first_sent:
            self._first_sent = True
            self.deadline = self.clock() + self.watchdog_ms
        self._emit(Kind.MODEL_INPUTS, payload, len(rows), self.wd)
        return self.latest

    @property
    def awaiting_feedback(self):
        return bool(self._gate)

    @locked
    def confirm_retained(self, image):
        """The caller has verified the generation, complete image and clock."""
        if (self.state != "ACTIVE" or self.latest is not image or self.pending
                or self._gate or image.status != Status.READY or image.error):
            raise RuntimeError("retained model is not ready")
        self.prepared = True

    @locked
    def request(self, command, *, steps=0):
        self.tick()
        command = Command(command)
        if self.state != "ACTIVE" or self.pending or self._gate:
            raise RuntimeError("not active or control in progress")
        if command == Command.START and not self.prepared:
            raise RuntimeError("initialize and confirm READY before START")
        if command == Command.BENCHMARK:
            if not 0 < steps <= 0xffffffff:
                raise ValueError("positive benchmark step count required")
            data = BENCHMARK.pack(steps)
        elif steps:
            raise ValueError("unexpected data")
        else:
            data = b""
        self._tx += 1
        self.pending = REQUEST.pack(self._tx, command) + data
        self.reply = None
        self._send_request()
        return self._tx

    def _send_request(self):
        self._resend_at = self.clock() + self.control_ms
        self._emit(Kind.SIMULATION_CONTROL_REQ, self.pending)

    def _response(self, frame):
        tx, cmd, code = RESPONSE.unpack_from(frame.payload)
        if (tx, cmd) != REQUEST.unpack_from(self.pending):
            return
        data = frame.payload[RESPONSE.size:]
        command, result = Command(cmd), Result(code)
        if result in (Result.FAILED, Result.REJECTED):
            ERROR.unpack(data)
        elif result == Result.COMPLETED and command == Command.BENCHMARK:
            steps, micros = MEASUREMENT.unpack(data)
            if not micros or steps != BENCHMARK.unpack_from(self.pending, REQUEST.size)[0]:
                raise ValueError("invalid measurement")
        elif data:
            raise ValueError("unexpected response data")
        self.reply = Reply(tx, command, result, data, frame.sequence)
        if result == Result.ACCEPTED:
            return
        self.pending = None
        if result == Result.COMPLETED:
            self.clock_enabled = self.prepared = False
            if command in (Command.INITIALIZE, Command.START):
                self._gate = frame.sequence
                self._confirm()

    def _confirm(self):
        # Responses and process images can arrive in either order.
        if not self._gate or not self.latest or self.latest.sequence <= self._gate:
            return
        status = self.latest.status
        if status == Status.FAULT:
            self._gate = 0
        elif self.reply.command == Command.INITIALIZE and status == Status.READY:
            self.prepared = True
            self._gate = 0
        elif self.reply.command == Command.START and status == Status.RUNNING:
            self._withdraw_target = None
            self._last_target = self.latest.step
            self.clock_enabled = True
            self._gate = 0
