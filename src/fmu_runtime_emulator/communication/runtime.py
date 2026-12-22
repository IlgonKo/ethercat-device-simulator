"""External endpoint. The host polls jobs and commits coherent outputs off-thread."""
from collections import OrderedDict
from dataclasses import dataclass

from .udp import Endpoint, locked
from .wire import (
    VERSION, BENCHMARK, ERROR, FORMATS, MEASUREMENT, REQUEST, RESPONSE,
    Command, Image, Kind, Layout, Reason, Reject, Result, Status, descriptors,
    name_bytes,
)


@dataclass(frozen=True)
class Job:
    session: int
    transaction_id: int
    command: Command
    steps: int = 0


class Runtime(Endpoint):
    def __init__(self, models, simulation_id, **options):
        super().__init__(**options)
        models = tuple(models)
        Layout(models, False)
        Layout(models, True)
        self.models = dict(models)
        self.simulation_id = simulation_id
        self.status = Status.INITIALIZING
        self.ready_to_connect = True
        self.retired = {}
        self.step = self.elapsed = self.error = 0
        self._clear()

    def _clear(self):
        self.inputs = self.outputs = self.peer = None
        self.job = self._output_rows = None
        self._started = self._high_tx = 0
        self.withdrawn = False
        self._history = OrderedDict()
        self._claimed = None

    def _shutdown(self):
        if self.session:
            self.retired[self.session] = self.clock() + 10000
        self._reset()
        self._clear()
        if self.status != Status.FAULT:
            self.status = Status.INITIALIZING

    def _tick(self, now):
        for sid, expiry in list(self.retired.items()):
            if now >= expiry:
                del self.retired[sid]
        if self.deadline is not None and now >= self.deadline:
            self.fault = "WATCHDOG" if self.last_seq else "FIRST_INPUT"
            self.stats["faults"] += 1
            self._shutdown()

    def _negotiate(self, addr, f):
        def reject(reason, name=""):
            message = ERROR.pack(reason) + (name_bytes(name) if name else bytes(1))
            self._emit(Kind.SESSION_REJECTED, message, to=addr, sid=f.session)

        if f.session in self.retired:
            return
        if f.version != VERSION:
            return reject(Reject.VERSION_MISMATCH)
        if self.session and (addr != self.peer or self.session != f.session):
            return reject(Reject.SESSION_BUSY)
        requested = {}
        for name, code, n_in, n_out in descriptors(f):
            if name in requested:
                return reject(Reject.DUPLICATE_INSTANCE, name)
            if name not in self.models:
                return reject(Reject.INSTANCE_NOT_FOUND, name)
            if self.models[name] != code:
                return reject(Reject.INTERFACE_MISMATCH, name)
            if FORMATS[code][0].size != n_in:
                return reject(Reject.INPUT_LENGTH_MISMATCH, name)
            if FORMATS[code][1].size != n_out:
                return reject(Reject.OUTPUT_LENGTH_MISMATCH, name)
            requested[name] = code
        if self.session:
            if f.payload != self.inputs.request:
                return reject(Reject.INTERFACE_MISMATCH)
        elif self.ready_to_connect:
            inputs = Layout(requested.items(), False)
            outputs = Layout(requested.items(), True)
            self.inputs, self.outputs = inputs, outputs
            self.peer, self.session = addr, f.session
            self.fault = None
            self.deadline = self.clock() + self.initial_ms
        else:
            return
        self._emit(Kind.SESSION_ESTABLISHED)

    def _handle(self, addr, f):
        if f.kind == Kind.SESSION_REQ:
            self._negotiate(addr, f)
            return
        if f.session != self.session or addr != self.peer or f.version != VERSION:
            return
        if f.kind == Kind.SIMULATION_CONTROL_REQ:
            self._control(f)
            return
        if f.kind != Kind.MODEL_INPUTS or f.sequence <= max(self.last_seq, self._started):
            return
        (step,), rows = self.inputs.unpack(f)
        if not self.last_seq and f.wd == 0:
            return
        if f.wd != self.seen_wd:
            self.seen_wd = f.wd
            self.deadline = self.clock() + self.watchdog_ms
        self.last_seq = f.sequence
        self.wd = (f.wd + 1) & 0xffff
        if self.status == Status.RUNNING and not self.error:
            # Newer images may withdraw outstanding work on a sustained lag.
            # The worker stops at the next common boundary. A late high target
            # must not restart it while cancellation is pending.
            if self.latest and step < self.latest.step:
                self.withdrawn = True
            if not self.withdrawn:
                self.latest = Image(f.session, f.sequence, f.wd, rows, step)

    def _reply(self, request, result, data=b"", *, remember=True):
        tx, cmd = REQUEST.unpack_from(request)
        response = RESPONSE.pack(tx, cmd, result) + data
        if remember:
            self._history[tx] = (request, response)
            if len(self._history) > 128:
                # Never evict the active job when rejecting overlapping requests.
                oldest = next(iter(self._history))
                if self.job and oldest == self.job.transaction_id:
                    self._history.move_to_end(oldest)
                self._history.popitem(last=False)
        self._emit(Kind.SIMULATION_CONTROL_RES, response)

    def _control(self, f):
        data = f.payload
        tx, cmd = REQUEST.unpack_from(data)

        def reject(reason, remember=True):
            self._reply(data, Result.REJECTED, ERROR.pack(reason), remember=remember)

        if tx in self._history:
            request, response = self._history[tx]
            if request != data:
                return reject(Reason.ID_CONFLICT, False)
            self._emit(Kind.SIMULATION_CONTROL_RES, response)
            return
        if tx <= self._high_tx:
            return reject(Reason.EXPIRED, False)
        self._high_tx = tx
        if self.job:
            return reject(Reason.BUSY)
        try:
            command = Command(cmd)
        except ValueError:
            return reject(Reason.BAD_ARGUMENT)
        extra = data[REQUEST.size:]
        steps = 0
        if command == Command.BENCHMARK:
            if len(extra) != BENCHMARK.size:
                return reject(Reason.BAD_ARGUMENT)
            steps = BENCHMARK.unpack(extra)[0]
            if not steps:
                return reject(Reason.BAD_ARGUMENT)
        elif extra:
            return reject(Reason.BAD_ARGUMENT)
        if self.status == Status.RUNNING or (
                self.status == Status.FAULT and command != Command.INITIALIZE):
            return reject(Reason.STATE)
        if command == Command.START and self.status != Status.READY:
            return reject(Reason.STATE)
        self._reply(data, Result.ACCEPTED)
        self.latest = None
        if command == Command.START:
            self.withdrawn = False
            self._started = f.sequence
            self.status = Status.RUNNING
            self._reply(data, Result.COMPLETED)
            self.cycle()
        else:
            self.status = (Status.BENCHMARKING if command == Command.BENCHMARK
                           else Status.INITIALIZING)
            self.job = Job(self.session, tx, command, steps)

    @locked
    def take_job(self):
        """Claim once for the host worker. Never execute model code on RX."""
        self.tick()
        if self.job is self._claimed:
            return None
        self._claimed = self.job
        return self.job

    @locked
    def finish(self, job, *, elapsed_us=0, initial_rows=None, error=0):
        """Commit the current host job once. Stale completions never cross sessions."""
        self.tick()
        if job is None or job is not self.job:
            return False
        request = self._history[job.transaction_id][0]
        result = Result.COMPLETED
        if error:
            data = ERROR.pack(error)
            result = Result.FAILED
            self.error, self.status = error, Status.FAULT
        elif job.command == Command.BENCHMARK:
            if elapsed_us <= 0:
                raise ValueError("benchmark requires measured microseconds")
            data = MEASUREMENT.pack(job.steps, elapsed_us)
            self.status = Status.INITIALIZING
        else:
            if initial_rows is None:
                raise ValueError("initial state required")
            rows = tuple(map(tuple, initial_rows))
            self.outputs.pack((0, 0, self.simulation_id, Status.READY, 0), rows)
            self._output_rows = rows
            self.step = self.elapsed = self.error = 0
            self.status = Status.READY
            data = b""
        self.job = None
        self._reply(request, result, data)
        self.cycle()
        return True

    @locked
    def retained(self, session):
        """Called only by the model owner after it has fenced all old motion."""
        self.tick()
        if (not session or session != self.session or self.error or self.job
                or self.status == Status.FAULT or self._output_rows is None):
            return False
        self.latest = None
        self.withdrawn = False
        self.status = Status.READY
        self.cycle()
        return True

    @locked
    def publish(self, session, rows, step, elapsed_us):
        """Only the host commits a complete initial image or a completed step."""
        self.tick()
        if not self.session or session != self.session:
            return False
        if self._output_rows is not None:
            if self.status != Status.RUNNING or self.latest is None:
                return False
            if not self.step < step <= self.latest.step or elapsed_us < self.elapsed:
                raise ValueError("invalid model progress")
        frozen = tuple(map(tuple, rows))
        self.outputs.pack((step, elapsed_us, self.simulation_id, self.status, self.error),
                          frozen)
        self.step, self.elapsed, self._output_rows = step, elapsed_us, frozen
        return True

    @locked
    def fail(self, session, error):
        self.tick()
        if not session or self.session != session or not 0 < error <= 65535:
            return False
        self.latest = None
        self.withdrawn = False
        if self.job:
            return self.finish(self.job, error=error)
        self.error, self.status = error, Status.FAULT
        self.cycle()
        return True

    @locked
    def cycle(self):
        """Send the last coherent snapshot even while the host is busy."""
        self.tick()
        if not self.session or self._output_rows is None:
            return False
        common = self.step, self.elapsed, self.simulation_id, self.status, self.error
        payload = self.outputs.pack(common, self._output_rows)
        self._emit(Kind.MODEL_OUTPUTS, payload, len(self.outputs.slots), self.wd)
        return True
