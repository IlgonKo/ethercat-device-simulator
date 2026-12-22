"""One time controller per DTC. Called only by the profile IPC dispatcher."""
from concurrent.futures import ThreadPoolExecutor
from enum import IntEnum

from functional_model.diagnostics.logging import log
from ..communication import Command, Result, Status
from ..communication.wire import ERROR, MEASUREMENT
from .benchmark import Measurement, STEPS
from .clock import SimulationClock, UNITY
from .performance import Performance


class State(IntEnum):
    NOT_READY = 0
    BENCHMARKING = 1
    READY = 2
    APPLYING = 3
    RUNNING = 4
    FAULT = 5


class TimeManager:
    def __init__(self, store, manual=False):
        self.state = State.NOT_READY
        self.clock = SimulationClock()
        self.performance = Performance()
        self.requested = UNITY
        self.available = 0
        self.manual = manual
        self.store = store
        self.cached = None if manual else store.load()
        self.worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix='benchmark-store')
        self.save = None
        self.measurement = self.cached
        self.phase = 'connect'
        self.confirm_step = None
        self.last_step = self.last_us = 0
        self.generation = None
        self.failure = None

    def close(self):
        self.worker.shutdown(wait=True)

    def fail(self, reason):
        if not self.failure:
            self.failure = reason
            self.state = State.FAULT
            self.phase = 'blocked'
            self.performance.achieved = 0

    def restore(self, image, *, rebuilt):
        """Resume only from a confirmed START for this exact model and step."""
        self.generation = image.session, image.simulation_id
        self.last_step, self.last_us = image.step, image.execution_us
        ratio = UNITY if rebuilt else self.clock.applied
        self.clock = SimulationClock()
        self.clock.target = image.step
        self.clock.applied = self.requested = ratio
        self.performance = Performance()
        self.confirm_step = None
        self.failure = None
        self.phase = 'running'
        self.state = State.APPLYING

    def request(self, value):
        if self.state not in (State.READY, State.APPLYING, State.RUNNING):
            raise RuntimeError('Time control unavailable')
        if not 10 <= value <= self.available or value % 10:
            raise ValueError('Ratio outside supported range or increment')
        if value == self.requested:
            return
        self.requested = value
        if self.phase == 'running':
            self.state = State.APPLYING
            self.confirm_step = None

    def _initialize(self, client):
        self.state = State.NOT_READY
        client.request(Command.INITIALIZE)
        self.phase = 'initialize'

    def _startup(self, c, image):
        if self.phase == 'connect':
            if self.cached is None:
                c.request(Command.BENCHMARK, steps=STEPS)
                self.state = State.BENCHMARKING
                self.phase = 'benchmark'
            else:
                self._initialize(c)
            return
        if c.pending:
            return
        if c.reply and c.reply.result in (Result.FAILED, Result.REJECTED):
            self.fail(f'{c.reply.command.name}_{c.reply.result.name}_{ERROR.unpack(c.reply.data)[0]}')
            return
        if self.phase == 'benchmark':
            self.measurement = Measurement(*MEASUREMENT.unpack(c.reply.data))
            self._initialize(c)
        elif self.phase == 'initialize' and c.prepared:
            if image.step or image.execution_us or not image.simulation_id:
                self.fail('INVALID_INITIAL_IMAGE')
                return
            self.generation = image.session, image.simulation_id
            if self.cached is None:
                # Never wait for fsync on the IPC/UDP path.
                self.save = self.worker.submit(self.store.save, self.measurement)
            self.phase = 'persist'
        elif self.phase == 'persist' and (not self.save or self.save.done()):
            if self.save:
                self.save.result()
            self.available = self.measurement.available
            self.state = State.READY
            self.phase = 'ready'
            log.emit('SYSTEM', 'Lifecycle', 'Simulation ready', available=self.available,
                     elapsed_us=self.measurement.elapsed_us, cached=bool(self.cached),
                     manual=self.manual)
        elif self.phase == 'ready' and not self.manual and self.requested <= self.available:
            c.request(Command.START)
            self.phase = 'start'
        elif self.phase == 'start' and c.clock_enabled:
            self.phase = 'running'
            self.state = State.APPLYING

    def update(self, c, now):
        """Consume a coherent client snapshot under its lock, before sending."""
        image = c.latest
        if image.status == Status.FAULT or image.error:
            self.fail(f'EXTERNAL_FAULT_{image.error}')
        elif self.generation and self.generation != (image.session, image.simulation_id):
            self.fail('SIMULATION_CHANGED')
        elif self.phase in ('persist', 'ready') and not c.prepared:
            self.fail('READY_LOST')
        if self.failure:
            return self.clock.target
        if self.phase != 'running':
            try:
                self._startup(c, image)
            except (ValueError, OSError, RuntimeError) as exc:
                self.fail(f'STARTUP_FAILED: {exc}')
            if self.phase != 'running':
                return self.clock.target

        if not c.clock_enabled:
            self.fail('RUNNING_LOST')
        elif not (self.last_step <= image.step <= self.clock.target
                  and self.last_us <= image.execution_us):
            self.fail('INVALID_MODEL_PROGRESS')
        if self.failure:
            return self.clock.target
        self.last_step, self.last_us = image.step, image.execution_us
        perf = self.performance
        warning = perf.warning_since is not None
        expired = perf.observe(now, image.step, image.execution_us,
                               changed=self.clock.applied != self.requested)
        if warning != (perf.warning_since is not None):
            log.emit('SYSTEM', 'Diagnostic', 'Simulation lag',
                     'INFO' if warning else 'WARN', active=not warning,
                     target=perf.history[0][1], completed=image.step)
        if expired:
            self.fail('MODEL_EXECUTION_LAG')
            return self.clock.target
        if self.confirm_step is not None and image.step >= self.confirm_step:
            self.state = State.RUNNING
            self.confirm_step = None
        return self.clock.advance(now, self.requested)

    def sent(self, now, target):
        """Only qualifying sends establish a deadline or confirmation barrier."""
        if self.phase != 'running':
            return
        previous = self.performance.history[-1][1] if self.performance.history else 0
        self.performance.sent(now, target)
        if self.state == State.APPLYING and self.confirm_step is None and target > max(previous, self.last_step):
            self.confirm_step = target
