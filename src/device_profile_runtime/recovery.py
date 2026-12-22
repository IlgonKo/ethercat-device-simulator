"""RF-032. Only the IPC owner changes recovery, OD and clock state."""
from secrets import token_hex
import struct

from functional_model.diagnostics.logging import log
from .communication import Command, Result, Status
from .communication.wire import MEASUREMENT
from .simulation_time.benchmark import Measurement, STEPS
from .simulation_time.clock import UNITY


class Recovery:
    def __init__(self, runtime):
        self.rt = runtime
        self.state = 'normal'
        self.reason = self.error = None
        self.rebuilt = False
        self.ticket = None
        self.candidate = None
        self.automatic = False
        self.previous = {}
        self.positions = {}

    def interrupt(self, reason, model):
        rt = self.rt
        self.automatic = (not model and not rt.model_fault and not self.positions and
                          (self.state == 'normal' or self.automatic) and
                          rt.time is not None and rt.time.phase in ('running', 'blocked')
                          and rt.time.generation is not None)
        self.reason = reason
        self.error = self.ticket = self.candidate = None
        self.state = 'blocked'
        self.rebuilt = False
        self.positions.clear()
        self.previous = {name: int(d.od.read(0x6064)) for name, d in rt.drives.items()}
        for drive in rt.drives.values():
            drive.inhibit()

    def status(self):
        rt, t, c = self.rt, self.rt.time, self.rt.client
        image = c.latest
        axes = {}
        for name, drive in rt.drives.items():
            axes[name] = dict(position=int(drive.od.read(0x6064)),
                              before=self.previous.get(name),
                              proposed=self.positions.get(name),
                              feedback_valid=not rt.blocked and not drive.position_pending
                              and rt.published is not None,
                              pending=drive.position_pending,
                              reset_required=drive.reset_required,
                              statusword=int(drive.od.read(0x6041)))
        return dict(state=self.state, reason=self.reason, error=self.error,
                    feedback_valid=not rt.blocked and rt.published is not None,
                    session=c.session, link=c.state, ticket=self.ticket,
                    simulation_id=image.simulation_id if image else None,
                    simulation_status=image.status.name if image else None,
                    simulation_error=image.error if image else None,
                    completed_step=image.step if image else None,
                    ratio=t.clock.applied if t else None, axes=axes)

    def _consistent(self, image):
        t = self.rt.time
        return (t.generation and t.generation[1] == image.simulation_id
                and t.last_step <= image.step <= t.clock.target
                and image.execution_us >= t.last_us and not image.error)

    def _start(self, image):
        c = self.rt.client
        if not self.rebuilt:
            c.confirm_retained(image)
        self.candidate = image
        c.request(Command.START)
        self.state = 'starting'

    def _refuse(self, reason):
        self.error = str(reason)
        self.automatic = False
        self.ticket = self.candidate = None
        self.positions.clear()
        self.state = 'blocked'
        log.emit('SYSTEM', 'Diagnostic', 'Recovery blocked', 'WARN', reason=self.error)

    def execute(self):
        rt = self.rt
        c, t = rt.client, rt.time
        if self.state != 'blocked' or c.state != 'ACTIVE' or not t or c.awaiting_feedback:
            raise ValueError('Recovery requires a blocked runtime and an active link')
        image = c.latest
        if image.status in (Status.RUNNING, Status.BENCHMARKING) or c.pending:
            raise ValueError('Wait for the execution boundary')
        self.error = None
        if image.status == Status.READY and self._consistent(image):
            axes, _ = rt._feedback(image, True)
            self.rebuilt = False
            pending = [(drive, values) for drive, values in axes if drive.position_pending]
            if pending:
                self._positions(image, pending)
            else:
                self._start(image)
        else:
            c.request(Command.INITIALIZE)
            self.state = 'initializing'
            self.rebuilt = True

    def accept(self, axis, ticket):
        rt = self.rt
        image = rt.client.latest
        if (self.state not in ('positions', 'normal') or not ticket or ticket != self.ticket
                or axis not in self.positions or not image or image.error
                or self.position_generation != (image.session, image.simulation_id)):
            raise ValueError('No matching position awaiting acceptance')
        axes, _ = rt._feedback(image, rt.client.clock_enabled)
        drive = rt.drives[axis]
        values = dict(axes)[drive]
        if values[0x6064, 0] != self.positions[axis] or values[0x606C, 0]:
            raise ValueError('Position changed. Recheck the model.')
        if self.state == 'positions':
            self._start(image)
        drive.position_pending = False
        drive.reset.clear()
        drive.accept(values, image.step)
        del self.positions[axis]
        if not self.positions:
            self.ticket = None
        log.emit('SYSTEM', 'Lifecycle', 'Recovery position accepted', axis=axis,
                 position=int(drive.od.read(0x6064)))

    def _initialized(self, image):
        rt, t = self.rt, self.rt.time
        if (not image.simulation_id or image.step or image.execution_us or image.error
                or (t.generation and image.simulation_id == t.generation[1])):
            raise ValueError('Expected a new, initialized generation')
        axes, _ = rt._feedback(image, False)
        # A first-ever startup can fail before the initial benchmark was
        # committed. Reuse a valid result, otherwise finish that missing step.
        if not t.measurement:
            rt.client.request(Command.BENCHMARK, steps=STEPS)
            self.state = 'benchmarking'
            return
        if self.state == 'initializing' and not t.cached and not t.available:
            t.save = t.worker.submit(t.store.save, t.measurement)
            self.state = 'persisting'
            return
        if self.state == 'persisting':
            if not t.save.done():
                return
            t.save.result()
        t.available = t.measurement.available
        if t.available < UNITY:
            raise ValueError('No valid benchmark supporting 1x')
        self._positions(image, axes)

    def _positions(self, image, axes):
        if any(values[0x606C, 0] != 0 for _, values in axes):
            raise ValueError('Axis not stationary')
        self.candidate = image
        if axes:
            self.state = 'positions'
            self.ticket = token_hex(8)
            self.position_generation = image.session, image.simulation_id
            for drive, values in axes:
                drive.position_pending = drive.unconfirmed_generation = True
                self.positions[drive.axis.device['id']] = values[0x6064, 0]
            log.emit('SYSTEM', 'Lifecycle', 'Waiting for recovery position acceptance')
        else:
            self._start(image)

    def _finish(self, image):
        rt, t = self.rt, self.rt.time
        rt._feedback(image, True)
        t.restore(image, rebuilt=self.rebuilt)
        rt.model_fault = rt.comm_fault = False
        for d in rt.drives.values():
            d.reset.clear()
        for diagnostic in rt.diagnostics:
            if diagnostic.value['history']['resolved_at'] is None:
                diagnostic.value['context']['feedback_valid'] = True
                diagnostic.resolve()
        self.state = 'normal'
        self.candidate = self.reason = self.error = None
        self.automatic = False
        log.emit('SYSTEM', 'Lifecycle', 'Simulation clock restored',
                 rebuilt=self.rebuilt, step=image.step, ratio=t.requested)

    def poll(self):
        """Never wait for the network, an operator or a model from this loop."""
        c = self.rt.client
        image = c.latest
        try:
            if self.state == 'blocked':
                if not self.automatic:
                    return
                if image.status != Status.READY or not self._consistent(image):
                    self.automatic = False
                    return
                self.execute()
                return
            # COMPLETED can arrive before READY. An old FAULT image cannot
            # veto a successful retry while the sequence fence is still open.
            if c.pending or c.awaiting_feedback:
                return
            if c.reply and c.reply.result in (Result.FAILED, Result.REJECTED):
                self._refuse(c.reply.result.name)
                return
            if image.status == Status.FAULT or image.error:
                self._refuse(f'External failure {image.error}')
                return
            if self.state == 'benchmarking':
                self.rt.time.measurement = Measurement(*MEASUREMENT.unpack(c.reply.data))
                c.request(Command.INITIALIZE)
                self.state = 'initializing'
                return
            if self.state in ('initializing', 'persisting'):
                if c.prepared:
                    self._initialized(image)
                return
            ref = self.candidate
            if (ref is None or image.session != ref.session
                    or image.simulation_id != ref.simulation_id
                    or image.step != ref.step or image.execution_us != ref.execution_us
                    or image.rows != ref.rows):
                self._refuse('Recovery baseline changed')
                return
            if self.state == 'positions' and not c.prepared:
                self._refuse('READY lost')
            elif self.state == 'starting' and c.clock_enabled:
                self._finish(image)
        except (ValueError, OverflowError, RuntimeError, struct.error, OSError) as exc:
            self._refuse(exc)
