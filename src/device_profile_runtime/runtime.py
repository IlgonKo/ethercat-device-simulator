"""One device image per local request. UDP reception is independent of IPC."""
import struct
from collections import deque
from queue import SimpleQueue
from time import monotonic_ns

from functional_model.diagnostics.logging import log
from functional_model.diagnostics.fault import Diagnostic
from .communication import Client, DRIVE, Status
from functional_model.remote_io.station import Station
from .devices import Devices
from .recovery import Recovery
from .simulation_time.manager import TimeManager
from .simulation_time.storage import BenchmarkStore
from .projection import Drive, IO, StationImage


class Runtime(Devices):
    def __init__(self, config, store, *, client=None, target_step=None, clock_ns=monotonic_ns, benchmark=False):
        self.client = None
        self.clock_ns = clock_ns
        self.target_step = target_step
        super().__init__(config, store)
        try:
            # Only explicit test drivers take over START and target generation.
            if config.interfaces and target_step is None:
                self.time = TimeManager(BenchmarkStore(store.root if store else config.state, config),
                                        manual=benchmark)
            self.profiles = [StationImage(d) if isinstance(d, Station) else Drive(d)
                             for d in self.devices]
            self.drives = {p.axis.device['id']:p for p in self.profiles if isinstance(p, Drive)}
            self.io = IO(self.profiles, config.interfaces)
            self.session = None
            self.request_id = self.sent = self.discarded = 0
            self.state = self.published = self.last_session = None
            self.comm_fault = self.model_fault = False
            self.reset_generation = None
            self.diagnostics = deque(maxlen=64)
            self.management = SimpleQueue()
            self.recovery = Recovery(self)
            if config.interfaces:
                self.client = client or Client(config.interfaces, **config.transport)
                if client is None:
                    self.client.open(('0.0.0.0', 0))
                    self.client.connect(config.peer)
        except Exception:
            self.close()
            raise

    def close(self):
        if self.client:
            self.client.close()
        if self.time:
            self.time.close()
        super().close()

    def dispatch(self, request):
        op = request['op']
        if op != 'snapshot':
            if op == 'write':
                seq = request.get('rx_sequence', 0)
                if type(seq) is not int or seq < 0:
                    raise ValueError('Invalid PDO sequence')
            reply = super().dispatch(request)
            if op == 'write' and 'error' not in reply:
                profile = self.profiles[request['slave_index']]
                key = request['index'],request['subindex']
                if isinstance(profile, Drive) and key in profile.rx:
                    profile.writes[key] = max(profile.sequence, seq)
            return reply
        try:
            updates = self._prepare(request)
        except (ValueError, KeyError, IndexError, TypeError, struct.error) as exc:
            self.discarded += 1
            return {'error':{'kind':'invalid_snapshot', 'message':str(exc)}}
        self.session, self.request_id = request['session'], request['request_id']
        for profile, item, update in zip(self.profiles,request['devices'],updates):
            profile.commit(item,update)
        if self.client:
            self._exchange()
        if log.on('DEVICE'):
            for drive in self.drives.values():
                drive.axis.log_snapshot(drive.active, int(drive.od.read(0x6041)),
                                        self.published is not None and not self.blocked)
        return dict(session=self.session, request_id=self.request_id,
                    devices=[dict(slave_index=i,values=p.feedback())
                             for i,p in enumerate(self.profiles)])

    def _prepare(self, request):
        sid, num, items = request['session'], request['request_id'], request['devices']
        if (not isinstance(sid,str) or not sid or self.session not in (None,sid)
                or type(num) is not int or num <= self.request_id
                or not isinstance(items,list) or len(items) != len(self.profiles)):
            raise ValueError('Stale or incomplete snapshot')
        updates = []
        for i,(profile,item) in enumerate(zip(self.profiles,items)):
            if (type(item['slave_index']) is not int or item['slave_index'] != i
                    or type(item['active']) is not bool or type(item['sequence']) is not int):
                raise ValueError('Invalid device identity or state')
            updates.append(profile.prepare(item))
        return updates

    def _exchange(self):
        c = self.client
        # Snapshot one image. Never wait here for an external model step.
        rows = [self.drives[name].inputs() if code == DRIVE
                else self.io.inputs(name) for name,code in self.config.interfaces]
        with c.lock:
            c.tick()
            image = prepared = None
            if self.last_session and self.last_session != c.session:
                self._fault(c.fault or 'SESSION_LOST')
                self.last_session = None
            if c.state == 'ACTIVE':
                # The shared clock and B7 use the same real-time observation.
                generation = (c.session, c.latest.simulation_id)
                if self.reset_generation != generation:
                    for drive in self.drives.values():
                        drive.reset.clear()
                    self.reset_generation = generation
                now = self.clock_ns() if self.time else None
                if self.time and self.blocked:
                    self.recovery.poll()
                if self.time:
                    # Validate the complete generation before accepting either a
                    # benchmark's initial image or a new completed-step counter.
                    if ((c.prepared or c.clock_enabled) and not self.blocked
                            and (c.session, c.latest.sequence) != self.published):
                        try:
                            prepared = self._feedback(c.latest, c.clock_enabled)
                        except (ValueError, OverflowError, struct.error):
                            self.time.fail('INVALID_MODEL_IMAGE')
                    target = self.time.update(c, now)
                    if self.time.failure and not self.blocked:
                        self._fault(self.time.failure, model=True)
                else:
                    target = self.target_step(c.latest)
                eligible = (c.clock_enabled and not self.blocked and not c.latest.error
                            and self.last_session in (None, c.session))
                now_ns = (now if self.time else self.clock_ns()) if eligible else None
                for i, (name, code) in enumerate(self.config.interfaces):
                    if code == DRIVE:
                        rows[i] = self.drives[name].with_fault_reset(rows[i], now_ns, c.latest.step)
                errors = c.stats['send_errors']
                if self.blocked and c.clock_enabled and self.recovery.state == 'blocked':
                    image = c.cycle(rows, withdraw=True)
                else:
                    image = c.cycle(rows, None if self.blocked else target)
                if image and self.time and not self.blocked and c.clock_enabled and c.stats['send_errors'] == errors:
                    self.time.sent(self.clock_ns(), target)
            state = (c.state, c.session, c.fault, image.status if image else None)
            running = c.clock_enabled
            wd = c.wd
            if self.last_session and self.last_session != state[1]:
                self._fault(state[2] or 'SESSION_LOST')
                self.last_session = None
            if not self.management.empty():
                self.management.get_nowait()(self.recovery)
        if state != self.state:
            self.state = state
            log.emit('SYSTEM','Lifecycle','External model link',state=state[0],
                     session=state[1],reason=state[2],status=state[3].name if state[3] is not None else '-')
        if not image:
            return
        self.last_session = image.session
        self.sent += 1
        if self.sent == 1 or log.due('DEBUG','snapshot'):
            metrics = {}
            if self.time:
                metrics.update(target=self.time.clock.target, applied=self.time.clock.applied,
                               achieved=self.time.performance.achieved,
                               execution_window_us=self.time.performance.cost_us)
            log.emit('DEBUG','Cycle','DTC snapshot',request=self.request_id,
                     images=self.sent,wd=wd,step=image.step,discarded=self.discarded, **metrics)
        if self.blocked and self.recovery.state != 'blocked':
            return
        if image.status == Status.FAULT or image.error:
            self._fault(f'EXTERNAL_FAULT_{image.error}', model=True)
            return
        if self.blocked or (self.time and self.time.phase not in ('ready', 'start', 'running')):
            return
        token = (image.session,image.sequence)
        if token == self.published:
            return
        try:
            axes, channels = prepared or self._feedback(image, running)
        except (ValueError, OverflowError, struct.error) as exc:
            self.discarded += 1
            log.emit('SYSTEM','Diagnostic','Invalid external feedback','WARN',reason=str(exc))
            return
        for drive,updates in axes:
            if not drive.position_pending:
                drive.accept(updates, image.step)
        for station,key,value in channels:
            station.tx[key] = value
        self.published = token

    def _feedback(self, image, running):
        axes, channels = [], []
        for (name,code),row in zip(self.config.interfaces,image.rows,strict=True):
            if code == DRIVE:
                drive = self.drives[name]
                updates = drive.prepare_feedback(row)
                sw = updates[0x6041,0]
                if not running and not sw & 8:
                    updates[0x6041,0] = (sw & ~0x146F) | 0x40
                axes.append((drive,updates))
            else:
                channels.extend(self.io.prepare_feedback(name,code,row))
        return axes, channels

    @property
    def blocked(self):
        return self.comm_fault or self.model_fault

    def _fault(self, reason, *, model=False):
        if model and self.model_fault:
            return
        if not model and self.comm_fault and self.recovery.state == 'blocked':
            return
        self.recovery.interrupt(reason, model)
        self.model_fault |= model
        self.comm_fault |= not model
        if self.time:
            self.time.fail(reason)
        self.diagnostics.append(Diagnostic(
            'MODEL_EXECUTION_FAULT' if model else 'EXTERNAL_MODEL_UNAVAILABLE',
            0, reason, source_type='model_host',
            context=dict(feedback_valid=False, devices=[d['id'] for d in self.config.devices])))
