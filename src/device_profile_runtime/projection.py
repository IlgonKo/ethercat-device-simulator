"""RF-028 process image boundary. No local model or simulation time source."""
import math
import struct

from functional_model.cia402_drive.profile.codec import decode_od_value, encode_od_value
from functional_model.diagnostics.fault import Diagnostic
from functional_model.diagnostics.logging import log
from .communication import CYLINDER, DELAY

# Physical quantities in ADR-013 order. The first three inputs are integers.
PHYSICAL = ((0x607A,0), (0x60FF,0), (0x6081,0), (0x6083,0), (0x6084,0),
            (0x6085,0), (0x607D,1), (0x607D,2), (0x607F,0), (0x2183,12),
            (0x6067,0), (0x6068,0), (0x2186,2), (0x2186,5))
SIGNAL_ORDER = {
    CYLINDER: (('extend', 'retract'), ('extended', 'retracted')),
    DELAY: (('command',), ('feedback',)),
}


def unpack_values(values, catalog):
    if not isinstance(values, list):
        raise ValueError('Expected OD list')
    result = {}
    for item in values:
        key = item['index'], item['subindex']
        if any(type(k) is not int for k in key) or key in result or key not in catalog:
            raise ValueError('Invalid OD key')
        raw = bytes.fromhex(item['data'])
        bits = catalog[key]['bits']
        if len(raw) != (bits+7)//8 or (bits == 1 and raw[0] > 1):
            raise ValueError('Invalid OD payload')
        result[key] = raw
    return result


def values_list(items):
    return [dict(index=i, subindex=s, data=v) for (i,s),v in items.items()]


class FaultResetPulse:
    """Stretch only observed CW B7 edges on the external image, never in the OD."""

    MASK = 0x0080
    HOLD_NS = 100_000_000

    def __init__(self):
        self.clear()

    def clear(self):
        # Require a new Low sample after startup, deactivation or link loss.
        self.previous = True
        self.high = False
        self.until = 0

    def apply(self, word, now_ns):
        if now_ns is None:
            self.clear()
            return word & ~self.MASK
        requested = bool(word & self.MASK)
        rising = requested and not self.previous
        self.previous = requested
        if now_ns >= self.until:
            if self.high:
                # Count the full Low interval from the first Low image, even
                # if there was an IPC gap. Never replay an edge seen while busy.
                self.high = False
                self.until = now_ns + self.HOLD_NS
            elif rising:
                self.high = True
                self.until = now_ns + self.HOLD_NS
        return word | self.MASK if self.high else word & ~self.MASK


class Drive:
    def __init__(self, axis):
        self.axis = axis
        self.adapter = axis.adapter
        self.od = axis.adapter.od
        self.rx = {k:e for k,e in axis.entries.items() if e['rx']}
        self.tx = {k:e for k,e in axis.entries.items() if e['tx']}
        self.sequence = 0
        self.writes = {}
        self.reset = FaultResetPulse()
        self.reset_required = self.position_pending = False
        self.unconfirmed_generation = False
        self.reset_step = None
        self.drive_fault = None
        self.active = False

    def prepare(self, item):
        seq = item['sequence']
        if seq < self.sequence:
            raise ValueError('Old axis snapshot')
        raw = unpack_values(item['values'], self.rx)
        if item['active'] and ((0x6040,0) not in raw or not seq):
            raise ValueError('Missing Controlword')
        if not item['active'] and raw:
            raise ValueError('Unexpected inactive updates')
        return {k:decode_od_value(self.od.definition(*k).data_type, v)
                for k,v in raw.items() if seq > max(self.sequence,self.writes.get(k,0))}

    def commit(self, item, updates):
        self.axis.parameter_save.poll()
        for (i,s), value in updates.items():
            self.od.write(i,value,s)
        self.sequence = item['sequence']
        self.active = item['active']
        if not self.active:
            self.od.write_internal(0x6040,0)

    def inhibit(self):
        self.reset.clear()
        self.reset_required = True
        self.reset_step = None
        self.publish({(0x6041, 0): (int(self.od.read(0x6041)) & ~0x146f) | 8})

    def with_fault_reset(self, row, now_ns, step=None):
        eligible = self.active and not self.position_pending
        word = self.reset.apply(row[0], now_ns if eligible else None)
        if self.reset_required:
            # A freshly created host may have no history of the interrupted
            # session. Veto Enable until a new reset has actually taken effect.
            if self.unconfirmed_generation:
                word &= ~8
            if self.reset_step is None and word & 128:
                self.reset_step = step
        return row if word == row[0] else (word, *row[1:])

    def inputs(self):
        cw = int(self.od.read(0x6040)) if self.active else 0

        def physical(i,s):
            x = self.adapter.units.read(i,s)
            if i in (0x607F,0x2183):
                x = abs(x)
            return x/1000 if i==0x6068 else x*self.adapter.angular_scale
        return (cw, int(self.od.read(0x6060)), int(self.od.read(0x605A)),
                *(physical(i,s) for i,s in PHYSICAL))

    def prepare_feedback(self, row):
        status, mode, position, velocity = row
        updates = {(0x6041,0):status, (0x6061,0):mode}
        for index, physical in ((0x6064,position),(0x606C,velocity)):
            unit = self.adapter.units.scales[index,0] * self.adapter.angular_scale
            raw = physical/unit
            if not math.isfinite(raw):
                raise ValueError('Invalid external axis value')
            updates[index,0] = round(raw)
        # Range-check every OD value before changing the first device.
        for key,value in updates.items():
            encode_od_value(self.od.definition(*key).data_type,value)
        return updates

    def accept(self, updates, step):
        sw = updates[0x6041, 0]
        if self.reset_required:
            if (not self.position_pending and self.reset_step is not None
                    and step > self.reset_step and sw & 0x6f == 0x40
                    and updates[0x606C, 0] == 0):
                self.reset_required = self.unconfirmed_generation = False
            else:
                updates[0x6041, 0] = (sw & ~0x146f) | 8
        if not self.reset_required:
            if sw & 8 and self.drive_fault is None:
                self.drive_fault = Diagnostic(
                    'AXIS_DRIVE_FAULT', self.axis.device['slave_index'],
                    'External drive reports Fault',
                    context=dict(feedback_valid=True, name=self.axis.device['id']))
            elif not sw & 8 and self.drive_fault:
                self.drive_fault.resolve()
                self.drive_fault = None
        self.publish(updates)

    def publish(self, updates):
        for (i,s),value in updates.items():
            self.od.write_internal(i,value,s)

    def feedback(self):
        return values_list({k:self.adapter.read_sdo(*k,e['bits']//8).hex()
                            for k,e in self.tx.items()})


class StationImage:
    def __init__(self, station):
        self.station = station
        entries = station.contract['entries']
        self.rx = {(e['index'],e['subindex']):e for e in entries if e.get('rx')}
        self.tx = {(e['index'],e['subindex']):e['initial'] for e in entries if e.get('tx')}
        self.sequence = 0
        self.active = False
        self.values = {}
        channels = {(c['slot'],c['kind'],c['channel']):c for c in station.contract['channels']}
        self.links = {}
        for b in station.device['bindings']:
            c = channels[b['slot'],b['kind'],b['channel']]
            self.links[b['instance'],b['signal']] = c['index'],c['subindex']

    def prepare(self, item):
        raw = unpack_values(item['values'],self.rx)
        if raw.keys()!=self.rx.keys() or item['sequence']<self.sequence:
            raise ValueError('Incomplete or old station snapshot')
        return {k:int.from_bytes(v,'little',signed=len(v)==2) for k,v in raw.items()}

    def commit(self, item, values):
        self.sequence = item['sequence']
        self.active = item['active']
        self.values = values if self.active else {}

    def feedback(self):
        if log.due('DEVICE', ('io', self.station.device['slave_index'])):
            channels = []
            for c in self.station.contract['channels']:
                key = c['index'], c['subindex']
                value = (self.values.get(key,0) if c['kind'] in ('DO','AO')
                         else int.from_bytes(bytes.fromhex(self.tx[key]),'little',signed=c['bits']==16))
                channels.append(dict(slot=c['slot'],kind=c['kind'],channel=c['channel'],value=value))
            log.emit('DEVICE','IO','Station snapshot',slave=self.station.device['slave_index'],
                     id=self.station.device['id'],active=self.active,channels=channels)
        return values_list(self.tx)


class IO:
    """Resolve CPX channels in model signal order once, across all stations."""

    def __init__(self, profiles, interfaces):
        links = {signal: (p, key) for p in profiles if isinstance(p, StationImage)
                 for signal, key in p.links.items()}
        self.sources = {}
        self.targets = {}
        for name, code in interfaces:
            if code not in SIGNAL_ORDER:
                continue
            inputs, outputs = SIGNAL_ORDER[code]
            self.sources[name] = tuple(links[name, s] for s in inputs)
            self.targets[name] = tuple(links.get((name, s)) for s in outputs)

    def inputs(self, name):
        # Only an inactive station substitutes OFF/0. All inputs exist and
        # an active station's snapshot has already passed completeness checks.
        return tuple(station.values[key] if station.active else 0
                     for station, key in self.sources[name])

    def prepare_feedback(self, name, code, row):
        changes = []
        for target, value in zip(self.targets[name], row, strict=True):
            if target is not None:
                station, key = target
                raw = struct.pack('<B' if code == CYLINDER else '<h', value)
                changes.append((station, key, raw.hex()))
        return changes
