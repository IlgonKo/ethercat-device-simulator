"""One device image per local request. UDP reception is independent of IPC."""
import struct
from time import monotonic_ns

from functional_model.diagnostics.logging import log
from functional_model.diagnostics.fault import Diagnostic
from .communication import Client, DRIVE, Status
from functional_model.remote_io.station import Station
from .devices import Devices
from .projection import Drive, IO, StationImage


class Runtime(Devices):
    def __init__(self, config, store, *, client=None, target_step=None, clock_ns=monotonic_ns):
        self.client = None
        self.clock_ns = clock_ns
        self.target_step = target_step or (lambda latest: latest.step)
        super().__init__(config, store)
        try:
            self.profiles = [StationImage(d) if isinstance(d, Station) else Drive(d)
                             for d in self.devices]
            self.drives = {p.axis.device['id']:p for p in self.profiles if isinstance(p, Drive)}
            self.io = IO(self.profiles, config.interfaces)
            self.session = None
            self.request_id = self.sent = self.discarded = 0
            self.state = self.published = self.last_session = None
            self.comm_fault = False
            self.reset_generation = None
            self.diagnostics = []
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
                                        self.published is not None and not self.comm_fault)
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
        # Freeze one immutable output only. No request/reply wait, local step
        # loop or time advance. RF-031 supplies the simulation target later.
        rows = [self.drives[name].inputs() if code == DRIVE
                else self.io.inputs(name) for name,code in self.config.interfaces]
        with c.lock:
            c.tick()
            image = None
            if c.state == 'ACTIVE':
                # Only the B7 hold depends on the active session. Keep OD
                # conversion outside the receiver lock and use one clock sample.
                generation = (c.session, c.latest.simulation_id)
                if self.reset_generation != generation:
                    for drive in self.drives.values():
                        drive.reset.clear()
                    self.reset_generation = generation
                eligible = (c.clock_enabled and not self.comm_fault and not c.latest.error
                            and self.last_session in (None, c.session))
                now_ns = self.clock_ns() if eligible else None
                for i, (name, code) in enumerate(self.config.interfaces):
                    if code == DRIVE:
                        rows[i] = self.drives[name].with_fault_reset(rows[i], now_ns)
                image = c.cycle(rows, self.target_step(c.latest))
            state = (c.state, c.session, c.fault, image.status if image else None)
            running = c.clock_enabled
            wd = c.wd
        if self.last_session and self.last_session != state[1]:
            self._fault(state[2] or 'SESSION_LOST')
            self.last_session = None
        if state != self.state:
            self.state = state
            log.emit('SYSTEM','Lifecycle','External model link',state=state[0],
                     session=state[1],reason=state[2],status=state[3].name if state[3] is not None else '-')
        if not image:
            return
        self.last_session = image.session
        self.sent += 1
        if self.sent == 1 or log.due('DEBUG','snapshot'):
            log.emit('DEBUG','Cycle','DTC snapshot',request=self.request_id,
                     images=self.sent,wd=wd,step=image.step,discarded=self.discarded)
        if image.status == Status.FAULT or image.error:
            self._fault(f'EXTERNAL_FAULT_{image.error}')
            return
        token = (image.session,image.sequence)
        if token == self.published:
            return
        try:
            axes, channels = [], []
            for (name,code),row in zip(self.config.interfaces,image.rows,strict=True):
                if code == DRIVE:
                    drive = self.drives[name]
                    updates = drive.prepare_feedback(row)
                    sw = updates[0x6041,0]
                    if self.comm_fault:
                        updates[0x6041,0] = (sw & ~0x146F) | 8
                    elif not running and not sw & 8:
                        updates[0x6041,0] = (sw & ~0x146F) | 0x40
                    axes.append((drive,updates))
                else:
                    channels.extend(self.io.prepare_feedback(name,code,row))
        except (ValueError, OverflowError, struct.error) as exc:
            self.discarded += 1
            log.emit('SYSTEM','Diagnostic','Invalid external feedback','WARN',reason=str(exc))
            return
        for drive,updates in axes:
            drive.publish(updates)
        for station,key,value in channels:
            station.tx[key] = value
        self.published = token

    def _fault(self, reason):
        # RF-032 owns the subsequent recovery handshake. Reconnection alone
        # must never clear a communication fault or replay a stored reset.
        if self.comm_fault:
            return
        self.comm_fault = True
        for drive in self.drives.values():
            drive.reset.clear()
            drive.publish({(0x6041,0):(int(drive.od.read(0x6041)) & ~0x146F) | 8})
        self.diagnostics.append(Diagnostic(
            'EXTERNAL_MODEL_UNAVAILABLE', 0, reason, source_type='model_host',
            context=dict(feedback_valid=False, devices=[d['id'] for d in self.config.devices])))
