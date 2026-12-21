"""UDP transport. No model work and no blocking request/response on a cycle."""
from collections import Counter
from functools import wraps
import select
import socket
import struct
import threading
import time
from zlib import crc32

from .wire import Frame, HEADER

FRAGMENT = struct.Struct("<4sQQIII")
MAGIC = b"DTCF"


def split(raw, limit):
    if len(raw) <= limit:
        yield raw
        return
    _, _, session, seq, *_ = HEADER.unpack_from(raw)
    size = limit - FRAGMENT.size
    checksum = crc32(raw)
    for offset in range(0, len(raw), size):
        yield (FRAGMENT.pack(MAGIC, session, seq, len(raw), offset, checksum)
               + raw[offset:offset + size])


class Assembly:
    """Bounded reassembly by endpoint, session and sequence. Never refresh on gaps."""
    def __init__(self):
        self.pending = {}

    def expire(self, now):
        for key, entry in list(self.pending.items()):
            if now >= entry[0]:
                del self.pending[key]

    def feed(self, addr, raw, now):
        if not raw.startswith(MAGIC):
            return Frame.decode(raw)
        _, sid, seq, total, start, checksum = FRAGMENT.unpack_from(raw)
        part = raw[FRAGMENT.size:]
        end = start + len(part)
        if not part or not HEADER.size <= total <= 65535 + HEADER.size or end > total:
            raise ValueError("invalid fragment dimensions")
        key = addr, sid, seq
        if key not in self.pending:
            if len(self.pending) >= 16:
                del self.pending[next(iter(self.pending))]
            self.pending[key] = (now + 250, total, checksum, {})
        _, length, check, pieces = self.pending[key]
        if (total, checksum) != (length, check):
            del self.pending[key]
            raise ValueError("mixed fragments")
        if pieces.get(start) == part:
            return None
        if len(pieces) >= 1024 or any(start < k + len(v) and end > k
                                     for k, v in pieces.items()):
            del self.pending[key]
            raise ValueError("overlap or too many fragments")
        pieces[start] = part
        if sum(map(len, pieces.values())) != total:
            return None
        del self.pending[key]
        data = b"".join(pieces[k] for k in sorted(pieces))
        if crc32(data) != checksum:
            raise ValueError("damaged image")
        frame = Frame.decode(data)
        if (frame.session, frame.sequence) != (sid, seq):
            raise ValueError("wrong fragment identity")
        return frame


def locked(method):
    @wraps(method)
    def call(self, *args, **kwargs):
        with self.lock:
            return method(self, *args, **kwargs)
    return call


def now_ms():
    return time.monotonic_ns() // 1_000_000


class Endpoint:
    """Use open() for a receiver thread, or inject send(addr, bytes) and tick()."""
    def __init__(self, *, clock=now_ms, send=None, limit=1200,
                 initial_ms=5000, watchdog_ms=500):
        if not 100 <= limit <= 65507 or min(initial_ms, watchdog_ms) <= 0:
            raise ValueError("invalid transport settings")
        self.clock, self.send, self.limit = clock, send, limit
        self.initial_ms, self.watchdog_ms = initial_ms, watchdog_ms
        self.lock = threading.RLock()
        self.stats = Counter()
        self.parts = Assembly()
        self.sock = self.thread = None
        self.stop = threading.Event()
        self.session = self.seq = self.last_seq = self.wd = self.seen_wd = 0
        self.deadline = None
        self.latest = self.fault = None
        self.peer = None

    def _reset(self, sid=0):
        self.session = sid
        self.last_seq = self.wd = self.seen_wd = 0
        self.latest = self.deadline = None
        self.parts.pending.clear()

    def _write(self, addr, raw):
        try:
            self.sock.sendto(raw, addr)
        except OSError:
            self.stats["send_errors"] += 1

    def _emit(self, kind, payload=b"", count=0, wd=0, *, to=None, sid=None):
        self.seq += 1
        packet = Frame(kind, sid or self.session, self.seq, payload, count, wd)
        for raw in split(packet.encode(), self.limit):
            self.send(to or self.peer, raw)
        self.stats["sent"] += 1
        return packet.sequence

    @locked
    def tick(self):
        now = self.clock()
        self.parts.expire(now)
        self._tick(now)

    @locked
    def receive(self, addr, raw):
        self.tick()
        try:
            frame = self.parts.feed(addr, raw, self.clock())
            if frame is not None:
                self._handle(addr, frame)
        except (ValueError, IndexError, struct.error):
            self.stats["invalid"] += 1

    def _run(self):
        while not self.stop.is_set():
            try:
                if not select.select([self.sock], [], [], .01)[0]:
                    self.tick()
                    continue
                raw, addr = self.sock.recvfrom(65535)
            except BlockingIOError:
                self.tick()
            except OSError:
                self.stats["receive_errors"] += 1
                self.tick()
            else:
                self.receive(addr, raw)

    def open(self, local=("127.0.0.1", 0)):
        if self.sock is not None or self.send is not None:
            raise RuntimeError("transport already configured")
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            sock.bind(local)
            sock.setblocking(False)
        except Exception:
            sock.close()
            raise
        self.sock = sock
        self.send = self._write
        self.stop.clear()
        self.thread = threading.Thread(target=self._run, daemon=True,
                                       name="M3-UDP-receive")
        self.thread.start()
        return sock.getsockname()

    def close(self):
        if self.sock is not None:
            self.stop.set()
            self.thread.join()
            self.sock.close()
            self.sock = self.send = self.thread = None
        with self.lock:
            self._shutdown()
