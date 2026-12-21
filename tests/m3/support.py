from device_profile_runtime.communication.client import Client
from device_profile_runtime.communication.wire import (
    DRIVE, CYLINDER, DELAY, Command, Result, Status, Frame, Kind,
)
from fmu_runtime_emulator.communication.runtime import Runtime

C = ("127.0.0.1", 35001)
R = ("127.0.0.1", 35002)
SINGLE = (("drive", DRIVE),)
DEMO = tuple((f"virtual-axis-{i}", DRIVE) for i in range(3)) + (
    ("loader1", CYLINDER), ("loader2", CYLINDER))
MIXED = DEMO + (("delay", DELAY),)


def rows(models, output=False, value=1):
    drive = ((0x27, -3, value, -1.) if output
             else (15, -3, -2, value, *([0.] * 13)))
    return tuple({DRIVE: drive, CYLINDER: (0, 1), DELAY: (-value,)}[code]
                 for _, code in models)


class Link:
    """An explicit monotonic clock and two datagram queues for fault injection."""
    def __init__(self, models=SINGLE, external=None, limit=1200):
        self.now = 0
        self.models = models
        self.up, self.down = [], []
        self.c = Client(models, clock=lambda: self.now, limit=limit,
                        send=lambda addr, packet: self.up.append(packet))
        self.r = Runtime(external or models, 55, clock=lambda: self.now,
                         limit=limit, send=lambda addr, packet: self.down.append(packet))

    def advance(self, ms):
        self.now += ms
        self.c.tick()
        self.r.tick()

    def to_r(self):
        while self.up:
            self.r.receive(C, self.up.pop(0))

    def to_c(self):
        while self.down:
            self.c.receive(R, self.down.pop(0))

    def initial(self):
        assert self.r.publish(self.r.session, rows(self.models, True), 0, 0)
        self.r.cycle()
        self.to_c()

    def join(self):
        self.c.connect(R)
        self.to_r()
        self.to_c()
        self.initial()
        self.exchange()

    def exchange(self, step=0, value=1):
        self.c.cycle(rows(self.models, value=value), step)
        self.to_r()
        self.r.cycle()
        self.to_c()

    def initialize(self):
        self.c.request(Command.INITIALIZE)
        self.to_r()
        assert self.r.finish(self.r.job, initial_rows=rows(self.models, True))
        self.to_c()
        assert self.c.prepared

    def start(self):
        self.initialize()
        self.c.request(Command.START)
        self.to_r()
        self.to_c()
        assert self.c.clock_enabled
