"""CMMT-compatible device OD and validation, independent of model execution."""
import math
from types import SimpleNamespace

from .errors import DeviceRejectedException
from .f_kr_units import FKrUnits
from ..profile.bridge import VirtualOdBridge
from ..profile.capabilities import DriveCapabilities
from ..profile.configured_od import ConfiguredObjectDictionary
from ..profile.codec import decode_od_value


class DriveOD:
    capabilities = DriveCapabilities(frozenset({1, 3, 6, 8, -3}))

    def __init__(self, profile, od=None):
        self.profile = profile
        od = od if od is not None else ConfiguredObjectDictionary(profile)
        od.overlay(0x605A, name="Quick stop option code", data_type="int16",
                   bit_size=16, access="rw", default=2)
        od.overlay(0x6085, name="Quick stop deceleration", data_type="uint32",
                   bit_size=32, access="rw", default=int(od.read(0x6084)))
        # CMMT REAL velocities are physical m/s (linear) or deg/s (rotary),
        # independent of the integer profile-velocity resolution.
        rotary = profile.description.preset == 'rotary_deg'
        for sub, label, value in ((2, 'Low', 10.0 if rotary else .010),
                                  (5, 'High', 20.0 if rotary else .020)):
            od.overlay(0x2186, sub, name=f'Jog {label} velocity', data_type='float32',
                       bit_size=32, access='rw', default=value)
        self.additional_od_keys = ((0x605A, 0), (0x6085, 0), (0x2186, 2), (0x2186, 5))
        self.units = FKrUnits(od)
        self.od = od
        self.persistent_roles = profile.persistent_roles + tuple(
            r for r in profile.pdo_configuration.rx if (r.index, r.subindex) == (0x6081, 0))
        self.persistent_roles += tuple(SimpleNamespace(index=index, subindex=sub)
                                       for index, sub in self.additional_od_keys)
        self.bridge = VirtualOdBridge(self.od, profile.pdo_configuration)
        mode = 'rotary' if profile.description.preset == 'rotary_deg' else 'linear'
        self.angular_scale = math.pi / 180 if mode == 'rotary' else 1.0

    def read_sdo(self, index, subindex, size):
        return self.bridge.read_sdo(index, subindex, size)

    def validate_mode(self, mode):
        # Zero is a valid idle/unselected input; no unsupported mode is executed.
        if mode != 0 and mode not in self.capabilities.modes:
            raise DeviceRejectedException(f'Unsupported mode {mode}')

    @staticmethod
    def validate_parameters(values):
        for sub in (2, 5):
            DriveOD.validate_jog_velocity(values[0x2186, sub])
        if values[(0x607D, 1)] > values[(0x607D, 2)]:
            raise ValueError("Minimum position limit exceeds maximum")
        if values[(0x605A, 0)] != 2 or values[(0x6085, 0)] <= 0:
            raise ValueError("Invalid Quick Stop configuration")

    @staticmethod
    def validate_jog_velocity(value):
        if not math.isfinite(value) or value < 0:
            raise ValueError('Jog velocity must be finite and nonnegative')

    def write_sdo(self, index, subindex, payload):
        definition = self.od.definition(index, subindex)
        if len(payload) != definition.bit_size // 8:
            raise ValueError("SDO length mismatch")
        value = decode_od_value(definition.data_type, payload)
        if index == 0x2186 and subindex in (2, 5):
            self.validate_jog_velocity(value)
        if (index, subindex) == (0x6060, 0):
            self.validate_mode(value)
        elif index == 0x607D and subindex in (1, 2):
            lo = value if subindex == 1 else self.od.read(index, 1)
            hi = value if subindex == 2 else self.od.read(index, 2)
            if lo > hi:
                raise ValueError("Minimum position limit exceeds maximum")
        elif (index, subindex) == (0x605A, 0) and value != 2:
            raise ValueError("Only Quick Stop option 2 is supported")
        elif (index, subindex) == (0x6085, 0) and value <= 0:
            raise ValueError("Quick Stop deceleration must be positive")
        self.bridge.write_sdo(index, subindex, payload)

    def apply_outputs(self, payload, keys=None):
        expected = sum(x.byte_length for x in self.profile.pdo_configuration.rx)
        if len(payload) != expected: raise ValueError('RxPDO length mismatch')
        offset = 0
        for entry in self.profile.pdo_configuration.rx:
            if (entry.index, entry.subindex) == (0x6060, 0) and (keys is None or (entry.index, entry.subindex) in keys):
                self.validate_mode(int.from_bytes(payload[offset:offset+entry.byte_length], 'little', signed=True))
            offset += entry.byte_length
        self.bridge.rxpdo_payload_to_od(payload, keys=keys)

    def read_inputs(self):
        return self.bridge.od_to_txpdo_payload()
