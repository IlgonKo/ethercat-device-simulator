"""Isolated C++ ESC frames, DTC, actual UDP and five native FMUs."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

from device_profile_runtime.management import call, listen
from device_profile_runtime.communication import Status
from tests.rf031.time_gear import AXIS, OUT, IN, RX, TX, session, wait_for

CONTROL = Path('/control')


def check(lab):
    rt = lab.runtime
    c = rt.client
    path = lab.root / 'recovery.sock'

    def operator(action, axis=None, ticket=None):
        data = call(path, action, axis, ticket)
        assert 'rejected' not in data, data
        return data

    def stopped():
        lab.until(lambda: rt.blocked and lab.sw & 0x146f == 8)
        assert int.from_bytes(lab.peer.sdo(0, 0x6041, 0), 'little') == lab.sw
        assert all(lab.read(5, i) == 5 for i in range(3))
        assert all(lab.peer.sdo(i, 0x1001, 0) == b'\0' for i in (1,2))

    def restored():
        lab.until(lambda: not rt.blocked and rt.time.phase == 'running' and lab.sw & 8
                  and not lab.velocity and rt.time.state == 4)
        pos = lab.ap
        for _ in range(15):
            lab.cycle()
            assert lab.ap == pos and lab.sw & 8 and not lab.velocity
            time.sleep(.003)
        assert rt.drives['rf031-x'].reset_required

    def arm():
        lab.cw = 0
        lab.until(lambda: not rt.drives['rf031-x'].reset.previous)
        lab.cw = 128
        lab.until(lambda: lab.sw & 0x6f == 0x40)
        lab.cw = 0
        lab.until(lambda: not rt.drives['rf031-x'].reset.high)
        for lab.cw, status in ((6,33),(7,35),(15,39)):
            lab.until(lambda: lab.sw & 0x6f == status)
        assert not lab.velocity

    def begin():
        lab.cw = 63
        lab.target = 65000 if lab.ap < 32000 else 0
        lab.until(lambda: lab.velocity and lab.sw & 0x1000)
        lab.cw = 15
        lab.until(lambda: not lab.sw & 0x1000 and lab.velocity)

    def interrupt(direction):
        begin()
        old, generation = c.session, c.latest.simulation_id
        before = c.latest.step
        tx, rx = c.send, c.receive
        try:
            if direction != 'outputs':
                c.send = lambda *args: None
            if direction != 'inputs':
                c.receive = lambda *args: None
            stopped()
            assert rt.comm_fault and not rt.model_fault
            previous = lab.io
            lab.analog += 111
            lab.cw = 128  # never replay a reset seen in the gap
            for _ in range(6):
                lab.cycle()
                assert previous == lab.io
        finally:
            c.send, c.receive = tx, rx
        if direction == 'both':
            lab.peer.state(1, 4)
            wait_for(lambda: not rt.profiles[1].active)
            # SAFE-OP payload must never reactivate a station after rejoin.
            lab.peer.command(11, OUT+AXIS.size, RX.pack(1, 555, 0, 0, 0, 15))
            wait_for(lambda: not rt.blocked, 4)
            lab.peer.state(1, 8)
            step = c.latest.step
            wait_for(lambda: c.latest.step >= step + 14)
            assert not rt.profiles[1].active and rt.profiles[2].active
            data = lab.peer.command(10, IN+AXIS.size, bytes(2*TX.size), 2)
            one, two = TX.iter_unpack(data)
            assert two[1] == 0 and one[2] == -lab.analog, (one, two)
            print('CPX SAFE-OP through reconnect: inactive AO=0, peer AO live')
        restored()
        assert c.session != old and c.latest.simulation_id == generation
        assert rt.time.clock.applied == 50
        assert before <= c.latest.step < before + 240
        lab.until(lambda: lab.io[1][1] == lab.analog)
        pos = lab.ap
        arm()
        assert lab.ap == pos
        print('Communication loss', direction, 'retained step', c.latest.step,
              'position', pos, 'I/O resumed with axis fault, fresh reset OK')

    def accept():
        lab.until(lambda: rt.recovery.state == 'positions')
        state = operator('status')
        assert state['axes']['rf031-x']['pending'] and not c.clock_enabled, state
        assert state['completed_step'] == 0
        assert 'rejected' in call(path, 'accept-position', 'rf031-x', 'obsolete')
        assert 'rejected' in call(path, 'execute')
        ticket = state['ticket']
        operator('accept-position', 'rf031-x', ticket)
        assert 'rejected' in call(path, 'accept-position', 'rf031-x', ticket)
        restored()
        assert lab.read(2) == 100 and lab.ap == 0

    with listen(rt, path):
        lab.motion()
        lab.apply(50)
        for direction in ('outputs', 'inputs', 'both'):
            interrupt(direction)
        lab.pp(20000)
        initial = c.latest.simulation_id
        begin()
        hold = CONTROL / 'hold'
        hold.touch()
        stopped()
        assert rt.model_fault and rt.time.failure == 'MODEL_EXECUTION_LAG'
        hold.unlink()
        lab.until(lambda: c.latest.status == Status.READY)
        frozen = c.latest.step
        time.sleep(.07)
        assert rt.blocked and c.latest.step == frozen and frozen < rt.time.clock.target
        operator('execute')
        restored()
        assert c.latest.simulation_id == initial and lab.read(2) == 50
        print('Lag recovery retained generation and ratio. Pending work discarded', frozen)
        arm()
        begin()
        fail = CONTROL / 'fail'
        fail.touch()
        stopped()
        fail.unlink()
        assert c.latest.status == Status.FAULT and c.latest.error == 3
        init = CONTROL / 'init-error'
        init.touch()
        operator('execute')
        lab.until(lambda: rt.recovery.state == 'blocked' and c.latest.error == 2)
        assert rt.model_fault and not c.clock_enabled
        init.unlink()
        data = subprocess.check_output([sys.executable, '-m', 'device_profile_runtime.management',
                                        '--socket', str(path), 'execute'], text=True)
        assert json.loads(data)['state'] == 'initializing', data
        accept()
        assert c.latest.simulation_id != initial and not c.latest.error
        print('Partial step, failed INITIALIZE, retry, manual acceptance and START OK')
        arm()
        initial = c.latest.simulation_id
        exit_file = CONTROL / 'exit'
        exit_file.touch()
        stopped()
        assert 'rejected' in call(path, 'execute')
        exit_file.unlink()
        lab.until(lambda: c.state == 'ACTIVE' and c.latest.simulation_id != initial, 8)
        assert rt.blocked and not c.clock_enabled
        operator('execute')
        accept()
        print('Process replacement and acceptance OK. Frames', lab.frames, 'WKC 3/3 + 3/3')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as state, session(state) as lab:
        check(lab)
