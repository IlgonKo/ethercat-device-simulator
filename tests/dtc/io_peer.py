"""Offline EtherCAT fixture for the RF-030 crossed CPX stations."""
from pathlib import Path
from struct import Struct

from . import test_dtc_frames as frames

# Slot 1 DI8, slot 2 DO8, slot 3 AIO 4/4. The final Rx byte contains
# four supply-control bits and padding, not a fifth analog channel.
RX, TX = Struct('<B4hB'), Struct('<B4h')
OUT, IN = 0x10000, 0x20000


class TwoStations(frames.SlaveFixture):
    example = Path(__file__).resolve().parents[2] / 'dtc/remote-io.env.example'

    def setUp(self):
        super().setUp()
        for i in range(2):
            self.peer.configure(i, OUT + RX.size*i, IN + TX.size*i, (RX.size, TX.size))
            self.assertEqual(self.peer.read(i, 0x130)[0] & 31, 8)

    def write_station(self, i, bits, analog=0):
        # Leave a non-zero value on unbound AO3 to detect accidental loopback.
        channels = [0, 0, 0, -111]
        channels[i] = analog
        data = RX.pack(bits, *channels, 15)
        self.peer.command(11, OUT + RX.size*i, data)

    def read_stations(self):
        data = self.peer.command(10, IN, bytes(2*TX.size), 2)
        return tuple(TX.iter_unpack(data))
