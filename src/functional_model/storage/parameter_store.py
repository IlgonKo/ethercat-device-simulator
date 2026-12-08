"""Versioned, atomically replaced parameter snapshots; runtime state is excluded."""
from functional_model.diagnostics.logging import log
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile

from functional_model.configuration import read_json, fields, name


class ParameterStore:
    def __init__(self, root):
        self.root = Path(root)
        self.lock = None

    def __enter__(self):
        self.root.mkdir(parents=True, exist_ok=True)
        self.lock = (self.root / '.lock').open('a+b')
        try:
            if os.name == 'nt':
                import msvcrt
                self.lock.seek(0)
                if not self.lock.read(1):
                    self.lock.write(b'0'); self.lock.flush()
                self.lock.seek(0)
                msvcrt.locking(self.lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.lock.close(); self.lock = None
            raise RuntimeError(f'Parameter storage already owned: {self.root}') from None
        return self

    def __exit__(self, *args):
        if self.lock:
            self.lock.close(); self.lock = None

    def path(self, model):
        identifier = model.device['id']
        name(identifier, 'axis id')
        return self.root / (identifier + '.json')

    @staticmethod
    def schema_version(model):
        return 4 if model.device["model"]["type"] == "f_kr_cmmt" else 1

    def identity(self, model):
        return {'type': model.device['type'],
                'model': {k: model.device['model'][k] for k in ('type', 'mode')}}

    @staticmethod
    def checksum(data):
        return hashlib.sha256(json.dumps(data, sort_keys=True, allow_nan=False).encode()).hexdigest()

    def load(self, model):
        path = self.path(model)
        if not path.exists():
            return False
        data = read_json(path)
        fields(data, ('schema_version', 'identity', 'values', 'checksum'), str(path))
        digest = data.pop('checksum')
        if self.checksum(data) != digest:
            raise ValueError(f'{path}: checksum mismatch')
        if type(data['schema_version']) is not int or data['schema_version'] != self.schema_version(model) or data['identity'] != self.identity(model):
            raise ValueError(f'{path}: incompatible parameter schema/type/model/mode')
        expected = model.parameter_values()
        values = data['values']
        if not isinstance(values, dict) or set(values) != set(expected):
            raise ValueError(f'{path}: parameter catalog mismatch')
        # Decode and validate everything before mutating the fresh model.
        from functional_model.cia402_drive.profile.codec import decode_od_value, encode_od_value
        decoded = []
        for key, original in expected.items():
            raw = values[key]
            if not isinstance(raw, str) or len(raw) != len(original):
                raise ValueError(f'{path}: invalid parameter length {key}')
            index, sub = (int(x, 16) for x in key.split(':'))
            definition = model.adapter.od.definition(index, sub)
            value = decode_od_value(definition.data_type, bytes.fromhex(raw))
            if isinstance(value, float) and not math.isfinite(value):
                raise ValueError(f'{path}: nonfinite parameter {key}')
            encode_od_value(definition.data_type, value, len(raw)//2)
            # Read-only units must still match this model's defaults.
            if definition.access.lower() == 'ro' and raw != original:
                raise ValueError(f'{path}: incompatible unit/scale {key}')
            decoded.append((index, sub, value))
        validate = getattr(model.adapter, 'validate_parameters', None)
        if validate: validate({(index, sub): value for index, sub, value in decoded})
        for index, sub, value in decoded:
            model.adapter.od.write(index, value, sub)
        log.emit('SYSTEM', 'Storage', 'Parameters restored', id=model.device['id'], path=str(path))
        return True

    def snapshot(self, model):
        if self.lock is None:
            raise RuntimeError('Parameter storage lock is required')
        validate = getattr(model.adapter, 'validate_parameters', None)
        if validate:
            validate({(r.index, r.subindex): model.adapter.od.read(r.index, r.subindex)
                      for r in model.persistent_roles()})
        data = dict(schema_version=self.schema_version(model), identity=self.identity(model), values=model.parameter_values())
        data['checksum'] = self.checksum(data)
        # Immutable bytes leave the OD/FMU thread; the worker never reads a model.
        return model.device['id'], json.dumps(data, indent=2, allow_nan=False).encode('utf-8')

    def save(self, model):
        self.write_snapshot(*self.snapshot(model))

    def write_snapshot(self, identifier, payload):
        if self.lock is None:
            raise RuntimeError('Parameter storage lock is required')
        name(identifier, 'axis id')
        target = self.root / (identifier + '.json')
        existed = target.exists()
        fd, temporary = tempfile.mkstemp(prefix='.' + target.name, dir=self.root)
        try:
            with os.fdopen(fd, 'wb') as stream:
                stream.write(payload)
                stream.flush(); os.fsync(stream.fileno())
            os.replace(temporary, target)
            if os.name != 'nt':
                directory = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY)
                try: os.fsync(directory)
                finally: os.close(directory)
        finally:
            Path(temporary).unlink(missing_ok=True)

        log.emit('SYSTEM', 'Storage', 'Parameters saved' if existed else 'Parameters created', id=identifier, path=str(target))
