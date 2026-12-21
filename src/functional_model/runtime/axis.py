from functional_model.cia402_drive.profile.codec import normalize_od_data_type
from functional_model.runtime.provenance import source_hash
from functional_model.diagnostics.logging import log
import time
import hashlib
import json
from functional_model.diagnostics.python_timing import stamp
from functional_model.diagnostics.fault import AxisFault, Diagnostic
from functional_model.cia402_drive.adapter.errors import DeviceRejectedException

TYPES = {'uint8': 'USINT', 'int8': 'SINT', 'uint16': 'UINT', 'int16': 'INT',
         'uint32': 'UDINT', 'int32': 'DINT', 'float32': 'REAL'}


def create_adapter(device):
    # Preserve the v1 factory without importing the local FMU stack in M3.
    from functional_model.cia402_drive.adapter.registry import create_adapter as factory
    return factory(device)


class Model:
    def __init__(self, device=None, *, adapter=None):
        self.device = device or dict(slave_index=0, id="axis-0", type="cia402-drive",
                                     model=dict(type="f_kr_cmmt", mode="linear"))
        self.store = None
        self.timing = None
        if adapter is None:
            adapter = create_adapter(self.device)
        self.adapter = adapter
        self.preset = self.adapter.profile.description.preset
        self.profile = self.adapter.profile
        self.rx = self.profile.pdo_configuration.rxpdo_objects()
        self.tx = self.profile.pdo_configuration.txpdo_objects()
        self.rx_size = sum(x.byte_length for x in self.rx)
        self.tx_size = sum(x.byte_length for x in self.tx)
        addresses = {(x.index, x.subindex) for x in self.rx + self.tx if x.index}
        addresses.update((x.index, x.subindex) for x in self.profile.required_non_pdo_od_roles())
        addresses.update(getattr(self.adapter, 'additional_od_keys', ()))
        self.entries = {}
        for index, subindex in sorted(addresses):
            d = self.adapter.od.definition(index, subindex)
            dtype = normalize_od_data_type(d.data_type)
            if dtype not in TYPES or d.bit_size not in (8, 16, 32):
                raise ValueError(f'Unsupported required entry {index:04x}:{subindex}: {dtype}')
            self.entries[index, subindex] = dict(index=index, subindex=subindex,
                name=d.name, type=TYPES[dtype], bits=d.bit_size, access=d.access.lower(),
                rx=bool(d.rxpdo), tx=bool(d.txpdo),
                initial=self.adapter.read_sdo(index, subindex, d.bit_size // 8).hex())
        self.last_cycle = None
        self.operation_active = False
        self.pp_armed = False
        self.cycles = 0
        self.source_hash = source_hash()
        self.fault_state = AxisFault(self.device['slave_index'], self.adapter.read_inputs())
        self.save_diagnostic = None
        from device_descriptions.cmmt_as.parameter_save import ParameterSaveMethod
        self.parameter_save = ParameterSaveMethod(self.adapter.od, self._prepare_save, self._save_completed)

    def describe(self):
        catalog = self.profile.esi_catalog
        vendor_id = self.profile.description.vendor_id
        result = dict(protocol=3, profile='cia402-drive',
                      preset=self.preset, model_source_hash=self.source_hash,
                      vendor=vendor_id, product=catalog.product_code,
                      revision=catalog.revision, entries=list(self.entries.values()))
        result['contract_hash'] = hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()
        return result

    def exchange(self, request):
        # OD-addressed IPC. No offsets, assignments or mapping generations.
        values, reads = request.get('values', []), request.get('reads', [])
        active = request.get('active', False)
        if type(active) is not bool: raise ValueError('active must be boolean')
        updates = {}
        for item in values:
            key = (item['index'], item['subindex'])
            entry, raw = self.entries[key], bytes.fromhex(item['data'])
            if key in updates or not entry['rx'] or len(raw)*8 != entry['bits']:
                raise ValueError('Invalid OD update')
            updates[key] = raw
        keys = [(item['index'], item['subindex']) for item in reads]
        if len(keys) != len(set(keys)) or any(k not in self.entries for k in keys):
            raise ValueError('Invalid OD read list')
        if not active:
            if self.operation_active and not self.fault_state.restart_required:
                try: self.adapter.deactivate()
                except Exception as exc:
                    self.fault_state.detect('AXIS_MODEL_EXECUTION_FAILED', str(exc), restart=True)
            self.operation_active, self.pp_armed = False, False
            result = self.dispatch({'op': 'idle'})
        else:
            self.operation_active = True
            # Canonical in-process representation only; omitted values come from
            # the current shared OD, never a previous IPC frame.
            payload = bytearray()
            for entry in self.rx:
                key = (entry.index, entry.subindex)
                payload.extend(updates.get(key, self.adapter.read_sdo(*key, entry.byte_length))
                               if entry.index else bytes(entry.byte_length))
            cw = int.from_bytes(payload[:2], 'little')
            if not cw & 0x10: self.pp_armed = True
            if not self.pp_armed: payload[:2] = (cw & ~0x10).to_bytes(2, 'little')
            result = self.dispatch({'op': 'cycle', 'data': payload.hex(), '_updated_keys': set(updates) | {(0x6040, 0)}})
        projected, offset = {}, 0
        raw = bytes.fromhex(result['data'])
        for entry in self.tx:
            if entry.index: projected[entry.index, entry.subindex] = raw[offset:offset+entry.byte_length]
            offset += entry.byte_length
        response = {k:v for k,v in result.items() if k != 'data'}
        response['values'] = [dict(index=k[0], subindex=k[1], data=(projected[k]
            if k in projected else self.adapter.read_sdo(*k, self.entries[k]['bits']//8)).hex()) for k in keys]
        for field in ('session', 'request_id'):
            if field in request: response[field] = request[field]
        self.log_snapshot(active, int.from_bytes(raw[:2], 'little'), result.get('feedback_valid',True))
        return response

    def log_snapshot(self, active, statusword, feedback_valid):
        if log.due('DEVICE', ('axis', self.device['slave_index'])):
            # Use existing OD values; never perform an SDO/FMI transaction to log.
            try:
                od = self.adapter.od
                log.emit('DEVICE', 'Axis', 'Axis snapshot (raw OD units)', slave=self.device['slave_index'],
                         id=self.device['id'], active=active, mode=od.read(0x6061,0),
                         statusword=f'0x{statusword:04x}',
                         target_position=od.read(0x607A,0), actual_position=od.read(0x6064,0),
                         actual_velocity=od.read(0x606C,0), feedback_valid=feedback_valid)
            except Exception: log.exception('Axis snapshot unavailable')

    def close(self):
        self.parameter_save.close()
        close = getattr(self.adapter, 'close', None)
        if close: close()

    def _prepare_save(self):
        if self.store is None:
            raise OSError('No parameter storage is configured')
        store = self.store
        identifier, snapshot = store.snapshot(self)
        return lambda: store.write_snapshot(identifier, snapshot)

    def _save_completed(self, error):
        if error is not None:
            if self.save_diagnostic is None:
                self.save_diagnostic = Diagnostic('PARAMETER_SAVE_FAILED', self.device['slave_index'],
                                                 str(error), latching=False, level='alarm')
        elif self.save_diagnostic:
            self.save_diagnostic.resolve()
            self.save_diagnostic = None

    def persistent_roles(self):
        return getattr(self.adapter, 'persistent_roles', self.profile.persistent_roles)

    def parameter_values(self):
        # Profile configuration parameters, not control/status/target/runtime data.
        return {f'{r.index:04x}:{r.subindex:02x}':
                self.adapter.read_sdo(r.index, r.subindex,
                    self.adapter.od.definition(r.index, r.subindex).bit_size // 8).hex()
                for r in self.persistent_roles()}

    def dispatch(self, request):
        self.parameter_save.poll()
        op = request['op']
        if op == 'exchange':
            return self.exchange(request)
        guard = self.fault_state
        if op == 'read' and request['index'] == 0x6041 and request['subindex'] == 0:
            if guard.phase != 'normal':
                return {'data': guard.response()['data'][:4]}
        if guard.restart_required and op in ('read', 'write'):
            return {'error': {'kind': 'sdo_abort', 'code': 0x08000022,
                              'message': 'Model requires manual Docker restart'}}
        if op not in ('cycle', 'idle'):
            try:
                return self._dispatch(request)
            except OSError as exc:
                if op == 'write' and (request.get('index'), request.get('subindex')) == (0x2005, 1):
                    # Storage failures do not invalidate an otherwise running model.
                    raise
                guard.detect('AXIS_MODEL_EXECUTION_FAILED', str(exc), restart=True)
                return {'error': {'kind': 'sdo_abort', 'code': 0x08000000,
                                  'message': 'Model access failed; manual restart required'}}
            except (DeviceRejectedException, KeyError, ValueError):
                raise
            except Exception as exc:
                log.exception('Axis access failed')
                guard.detect('AXIS_MODEL_EXECUTION_FAILED', str(exc), restart=True)
                return {'error': {'kind': 'sdo_abort', 'code': 0x08000000,
                                  'message': 'Model execution failed; manual restart required'}}
        resetting = False
        try:
            if op == 'cycle':
                payload = bytes.fromhex(request['data'])
                if len(payload) != self.rx_size:
                    raise DeviceRejectedException('RxPDO length mismatch')
                payload, resetting = guard.prepare(payload)
                if payload is None:
                    self.last_cycle = None
                    return guard.response()
                if resetting:
                    self.last_cycle = None
                    if guard.fault.value['definition']['code'] == 'AXIS_ADAPTER_FAULT':
                        # The model may still be internally enabled after a rejected
                        # PDO. Disable it before pulsing reset; never step old motion.
                        self.adapter.apply_outputs(b'\x00\x00' + payload[2:], keys=request.get('_updated_keys'))
                        self.adapter.step(.002)
                request = dict(request, data=payload.hex())
            elif guard.phase != 'normal':
                self.last_cycle = None
                return guard.response()
            result = self._dispatch(request)
            try:
                guard.accept(bytes.fromhex(result['data']), resetting)
            except (ValueError, TypeError, KeyError) as exc:
                guard.detect('AXIS_MODEL_OUTPUT_INVALID', str(exc), restart=True)
                self.last_cycle = None
        except DeviceRejectedException as exc:
            guard.detect('AXIS_ADAPTER_FAULT', str(exc))
            self.last_cycle = None
        except Exception as exc:
            log.exception('Axis execution failed')
            guard.detect('AXIS_MODEL_EXECUTION_FAILED', str(exc), restart=True)
            self.last_cycle = None
        if guard.phase == 'normal' and guard.fault is None:
            return result
        return dict(guard.response(), cycles=self.cycles)

    def _dispatch(self, request):
        op = request['op']
        if op == 'describe':
            return self.describe()
        if op in ('read', 'write'):
            index, sub = request['index'], request['subindex']
            entry = self.entries[index, sub]
            if op == 'read':
                if entry['access'] == 'wo':
                    raise ValueError('Write-only object')
                return {'data': self.adapter.read_sdo(index, sub, entry['bits'] // 8).hex()}
            payload = bytes.fromhex(request['data'])
            if len(payload) != entry['bits'] // 8:
                raise ValueError('SDO length mismatch')
            self.profile.description.write_sdo(self.adapter, index, sub, payload,
                                              entry['access'], self.parameter_save)
            return {}
        if op == 'cycle':
            payload = bytes.fromhex(request['data'])
            if len(payload) != self.rx_size:
                raise ValueError('RxPDO length mismatch')
            now = time.monotonic()
            dt = 0.01 if self.last_cycle is None else now - self.last_cycle
            if dt > 0.1:
                raise RuntimeError('PDO gap exceeds 100 ms; restart the test session')
            self.last_cycle = now
            if self.timing:
                begin = stamp()
                self.adapter.apply_outputs(payload) if request.get('_updated_keys') is None else self.adapter.apply_outputs(payload, keys=request['_updated_keys'])
                after_rx = stamp()
                self.adapter.step(dt)
                after_model = stamp()
                result = self.adapter.read_inputs().hex()
                after_tx = stamp()
                key = f"axis_{self.device['slave_index']}_"
                self.timing.add(key+'rxpdo', begin, after_rx)
                self.timing.add(key+'model', after_rx, after_model)
                self.timing.add(key+'txpdo', after_model, after_tx)
                self.timing.add(key+'cycle_core', begin, after_tx)
            else:
                self.adapter.apply_outputs(payload) if request.get('_updated_keys') is None else self.adapter.apply_outputs(payload, keys=request['_updated_keys'])
                self.adapter.step(dt)
                result = self.adapter.read_inputs().hex()
            self.cycles += 1
            return {'data': result, 'cycles': self.cycles}
        if op == 'idle':
            self.last_cycle = None
            return {'data': self.adapter.read_inputs().hex()}
        raise ValueError(f'Unknown operation: {op}')


