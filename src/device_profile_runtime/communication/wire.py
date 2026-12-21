"""M3 v1 datagrams. Self-contained so either endpoint can ship on its own."""
from dataclasses import dataclass
from enum import IntEnum
from math import isfinite
import re
from struct import Struct

VERSION = 1
HEADER = Struct("<HHQQHHH")
DESCRIPTOR = Struct("<HHH")
BLOCK = Struct("<HH")
INPUT = Struct("<Q")
OUTPUT = Struct("<QQQHH")
REQUEST = Struct("<IH")
RESPONSE = Struct("<IHH")
BENCHMARK = Struct("<I")          # requested fixed steps
MEASUREMENT = Struct("<QQ")       # measured steps, execution microseconds
ERROR = Struct("<H")
NAME = re.compile(rb"[A-Za-z0-9][A-Za-z0-9_-]{0,63}")
DRIVE, CYLINDER, DELAY = 1, 0x101, 0x201
# ADR-013 variable order, two UInt8 booleans, or one signed raw value.
FORMATS = {
    DRIVE: (Struct("<Hbh14d"), Struct("<Hb2d")),
    CYLINDER: (Struct("<BB"), Struct("<BB")),
    DELAY: (Struct("<h"), Struct("<h")),
}


class Kind(IntEnum):
    MODEL_INPUTS = 1
    MODEL_OUTPUTS = 2
    SESSION_REQ = 0x10
    SESSION_ESTABLISHED = 0x11
    SESSION_REJECTED = 0x12
    SIMULATION_CONTROL_REQ = 0x20
    SIMULATION_CONTROL_RES = 0x21


class Reject(IntEnum):
    VERSION_MISMATCH = 1
    INSTANCE_NOT_FOUND = 2
    INTERFACE_MISMATCH = 3
    INPUT_LENGTH_MISMATCH = 4
    OUTPUT_LENGTH_MISMATCH = 5
    DUPLICATE_INSTANCE = 6
    SESSION_BUSY = 7


class Status(IntEnum):
    INITIALIZING = 0
    BENCHMARKING = 1
    READY = 2
    RUNNING = 3
    FAULT = 4


class Command(IntEnum):
    BENCHMARK = 1
    INITIALIZE = 2
    START = 3


class Result(IntEnum):
    ACCEPTED = 1
    COMPLETED = 2
    FAILED = 3
    REJECTED = 4


class Reason(IntEnum):
    STATE = 1
    BUSY = 2
    ID_CONFLICT = 3
    BAD_ARGUMENT = 4
    EXPIRED = 5


@dataclass(frozen=True)
class Frame:
    kind: Kind
    session: int
    sequence: int
    payload: bytes = b""
    count: int = 0
    wd: int = 0
    version: int = VERSION

    def encode(self):
        return HEADER.pack(self.version, self.kind, self.session, self.sequence,
                           self.count, len(self.payload), self.wd) + self.payload

    @classmethod
    def decode(cls, raw):
        v, k, sid, seq, count, size, wd = HEADER.unpack_from(raw)
        if len(raw) != HEADER.size + size or not sid or not seq:
            raise ValueError("invalid header")
        kind = Kind(k)
        if kind not in (Kind.MODEL_INPUTS, Kind.MODEL_OUTPUTS):
            if wd or (kind != Kind.SESSION_REQ and count):
                raise ValueError("unexpected control header fields")
        if kind == Kind.SESSION_ESTABLISHED and size:
            raise ValueError("unexpected session payload")
        return cls(kind, sid, seq, raw[HEADER.size:], count, wd, v)


def name_bytes(name):
    raw = name.encode("ascii")
    if not NAME.fullmatch(raw):
        raise ValueError("invalid name")
    return bytes([len(raw)]) + raw


def read_name(data, offset):
    size = data[offset]
    end = offset + size + 1
    raw = data[offset + 1:end]
    if end > len(data) or not NAME.fullmatch(raw):
        raise ValueError("invalid name")
    return raw.decode("ascii"), end


def descriptors(frame):
    pos = 0
    if not frame.count:
        raise ValueError("empty session")
    items = []
    for _ in range(frame.count):
        name, pos = read_name(frame.payload, pos)
        items.append((name, *DESCRIPTOR.unpack_from(frame.payload, pos)))
        pos += DESCRIPTOR.size
    if pos != len(frame.payload):
        raise ValueError("trailing data")
    return items


def check_values(code, values):
    if code == CYLINDER and any(x not in (0, 1) for x in values):
        raise ValueError("invalid boolean")
    if code == DRIVE and not all(map(isfinite, values)):
        raise ValueError("nonfinite signal")


class Layout:
    """Compile fixed block offsets once. A send buffer is owned by one endpoint."""
    def __init__(self, models, outputs):
        self.prefix = OUTPUT if outputs else INPUT
        self.slots = []
        self.names = []
        self.buffer = bytearray(self.prefix.size)
        request = bytearray()
        for name, code in models:
            if code not in FORMATS or name in self.names:
                raise ValueError("unknown interface or duplicate instance")
            self.names.append(name)
            key = name_bytes(name)
            pair = FORMATS[code]
            request.extend(key + DESCRIPTOR.pack(code, pair[0].size, pair[1].size))
            fmt = pair[int(outputs)]
            tag = key + BLOCK.pack(code, fmt.size)
            index = len(self.buffer)
            self.buffer.extend(tag)
            self.slots.append((index, tag, len(self.buffer), code, fmt))
            self.buffer.extend(bytes(fmt.size))
        if not self.slots or max(len(request), len(self.buffer)) > 65535:
            raise ValueError("empty or oversized layout")
        self.request = bytes(request)

    def pack(self, common, rows):
        if len(rows) != len(self.slots):
            raise ValueError("incomplete image")
        self.prefix.pack_into(self.buffer, 0, *common)
        for (_, _, offset, code, fmt), row in zip(self.slots, rows):
            check_values(code, row)
            fmt.pack_into(self.buffer, offset, *row)
        return bytes(self.buffer)

    def unpack(self, frame):
        data = frame.payload
        if frame.count != len(self.slots) or len(data) != len(self.buffer):
            raise ValueError("unexpected layout size")
        rows = []
        for index, tag, offset, code, fmt in self.slots:
            if not data.startswith(tag, index):
                raise ValueError("layout changed")
            row = fmt.unpack_from(data, offset)
            check_values(code, row)
            rows.append(row)
        return self.prefix.unpack_from(data), tuple(rows)


@dataclass(frozen=True)
class Image:
    session: int
    sequence: int
    wd: int
    rows: tuple
    step: int
    execution_us: int = 0
    simulation_id: int = 0
    status: Status | None = None
    error: int = 0
