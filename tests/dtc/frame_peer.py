"""Minimal master for the inherited socketpair. No network or hardware access."""
import socket
import struct
import time


class FramePeer:
    # small dynamic map, controlword + target position / statusword + position
    rx = (0x60400010, 0x607A0020)
    tx = (0x60410010, 0x60640020)

    def __init__(self, connection):
        self.socket = connection
        self.socket.settimeout(3)
        self.counter = 0

    def exchange(self, *commands):
        parts = []
        for i, (cmd, addr, data) in enumerate(commands):
            more = 0x8000 if i + 1 < len(commands) else 0
            parts.append(struct.pack('<BBIHH', cmd, i, addr, len(data)|more, 0) + data + bytes(2))
        frame = b''.join(parts)
        wire = bytes.fromhex('ffffffffffff02000000000188a4') + struct.pack('<H',len(frame)|0x1000) + frame
        self.socket.sendall(wire.ljust(60, b'\0'))
        response = self.socket.recv(1518)
        if len(response) != max(len(wire), 60):
            raise AssertionError(f'Invalid frame size: {len(response)}')
        results = []
        pos = 16
        for part in parts:
            end = pos + len(part)
            results.append((response[pos+10:end-2], int.from_bytes(response[end-2:end], 'little')))
            pos = end
        return results

    def command(self, cmd, addr, data, expected=1):
        result, wkc = self.exchange((cmd, addr, data))[0]
        if wkc != expected:
            raise AssertionError(f'cmd={cmd} addr={addr:#x} WKC={wkc}/{expected}')
        return result

    def write(self, i, reg, data):
        self.command(2, (reg << 16) | (-i & 65535), data)

    def read(self, i, reg, size=2):
        return self.command(1, (reg << 16) | (-i & 65535), bytes(size))

    def state(self, i, state):
        self.write(i, 0x120, struct.pack('<H',state))
        end = time.monotonic()+.3
        while time.monotonic()<end:
            actual = self.read(i,0x130)[0] & 31
            if actual == state:
                return
            time.sleep(.001)
        raise AssertionError((i, state, actual, self.read(i,0x134).hex()))

    def sdo(self, i, index, sub, data=b''):
        self.counter = self.counter%7+1
        cmd = {0:0x40, 1:0x2f, 2:0x2b, 4:0x23}[len(data)]
        req = struct.pack('<HHBBHBHB',10,0,0,3|(self.counter<<4),0x2000,cmd,index,sub)
        self.write(i,0x1000,(req+data).ljust(128,b'\0'))
        end = time.monotonic()+.5
        while time.monotonic()<end:
            if self.read(i,0x80d,1)[0] & 8:
                reply = self.read(i,0x1400,128)
                if reply[9:12] != req[9:12] or reply[8] == 0x80:
                    raise ValueError(f'SDO {index:#x}:{sub} {reply[:16].hex()}')
                return reply[12:16-((reply[8]>>2)&3)]
            time.sleep(.0005)
        raise AssertionError(f'SDO timeout {index:#x}:{sub}')

    def configure(self, i, rx_start, tx_start, sizes=None):
        rx, tx = sizes or tuple(sum(entry & 0xff for entry in entries) // 8
                                for entries in (self.rx, self.tx))
        for j,(base,length,ctl) in enumerate([(0x1000,128,0x26),(0x1400,128,0x22),
                                             (0x1800,rx,0x64),(0x1c00,tx,0x20)]):
            self.write(i,0x800+8*j,struct.pack('<HHBBBB',base,length,ctl,0,1,0))
        for j,(offset,physical,length,kind) in enumerate([(rx_start,0x1800,rx,2),(tx_start,0x1c00,tx,1)]):
            self.write(i,0x600+16*j,struct.pack('<IHBBHBBB3x',offset,length,0,7,physical,0,kind,1))
        self.state(i,2)
        if not sizes:
            for assign, pdo, entries in ((0x1c12,0x1600,self.rx),(0x1c13,0x1a00,self.tx)):
                self.sdo(i,assign,0,b'\0')
                self.sdo(i,pdo,0,b'\0')
                for k,v in enumerate(entries):
                    self.sdo(i,pdo,k+1,struct.pack('<I',v))
                self.sdo(i,pdo,0,bytes([len(entries)]))
                self.sdo(i,assign,1,struct.pack('<H',pdo))
                self.sdo(i,assign,0,b'\1')
        self.state(i,4)
        self.command(11,rx_start,bytes(rx))
        self.state(i,8)
        self.command(11,rx_start,bytes(rx))
