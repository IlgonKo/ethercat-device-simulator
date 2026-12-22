"""Exercise the actual C++ Slave event loop with no NIC."""
import json
import os
from pathlib import Path
import socket
import subprocess
import tempfile
import threading
import time
import unittest

from device_profile_runtime.configuration import parse
from device_profile_runtime.devices import Devices, ProfileStore
from functional_model.configuration import read_env
from functional_model.ipc.server import serve
from .test_dtc_devices import EXAMPLE
from .frame_peer import FramePeer

BINARY = Path(os.getenv('DTC_TEST_BINARY','build/rf028/native/cmmt_simulator'))


def wait_for(condition, timeout=2):
    end=time.monotonic()+timeout
    while time.monotonic()<end:
        if condition():
            return
        time.sleep(.001)
    raise AssertionError('Condition timed out')


class MockRuntime(Devices):
    def __init__(self, *args):
        super().__init__(*args)
        self.history=[]
        self.paused=threading.Event()
        self.blocked=threading.Event()
        self.bad=False
        self.status=0x21
        self.alternate=False

    def dispatch(self,request):
        if request['op']!='snapshot':
            return super().dispatch(request)
        self.history.append(request)
        if self.paused.is_set():
            self.blocked.set()
            wait_for(lambda: not self.paused.is_set())
        if self.alternate:
            self.status = 0x21 if request['request_id']%2 else 0x23
        reply=[]
        for i,d in enumerate(self.devices):
            values=[]
            entries = d.entries.values() if hasattr(d,'entries') else d.contract['entries']
            for e in entries:
                if not e.get('tx'):
                    continue
                v = self.status.to_bytes(2,'little').hex() if e['index']==0x6041 else e['initial']
                values.append(dict(index=e['index'],subindex=e['subindex'],data=v))
            reply.append(dict(slave_index=i,values=values))
        if self.bad:
            reply[-1]['values'].pop()
        return dict(session=request['session'],request_id=request['request_id'],devices=reply)


@unittest.skipUnless(BINARY.is_file(),'Build the RF-028 Slave first')
class SlaveFixture(unittest.TestCase):
    example = EXAMPLE

    def create_runtime(self, config, store):
        return MockRuntime(config, store)

    def ready(self):
        return len(self.runtime.history)>2

    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        config=parse(read_env(self.example),self.root)
        store=ProfileStore(self.root)
        store.__enter__()
        self.addCleanup(store.__exit__,None,None,None)
        self.runtime=self.create_runtime(config,store)
        self.addCleanup(self.runtime.close)
        self.runtime.generate(self.root)
        path=self.root/'rpc'
        thread=threading.Thread(target=serve,args=(self.runtime,path),daemon=True)
        thread.start()
        self.addCleanup(thread.join,2)
        wait_for(path.exists)
        a,b=socket.socketpair(socket.AF_UNIX,socket.SOCK_SEQPACKET)
        self.addCleanup(a.close)
        self.stats=self.enterContext(tempfile.TemporaryFile(mode='w+'))
        env=dict(os.environ,DEVICE_SIMULATOR_STATE_DIR=str(self.root),
                 DEVICE_SIMULATOR_DEBUG_LOGS='1',DEVICE_SIMULATOR_LOG_FORMAT='json',
                 DEVICE_SIMULATOR_DEBUG_LOG_PERIOD='5',
                 DEVICE_SIMULATOR_MODEL_TIMEOUT_MS='800')
        with b:
            self.slave=subprocess.Popen([BINARY,'--offline',self.root/'cmmt.json',
                                         self.root/'contract.json',path],stdin=b,env=env,stdout=self.stats)
        self.addCleanup(self.stop)
        self.peer=FramePeer(a)
        wait_for(self.ready)

    def stop(self):
        if isinstance(self.runtime,MockRuntime):
            self.runtime.paused.clear()
        self.slave.terminate()
        self.assertEqual(self.slave.wait(timeout=3),0)
        self.stats.seek(0)
        stats=[json.loads(line) for line in self.stats if '"event":"simulator-timing"' in line]
        self.assertTrue(stats)
        if getattr(self,'expect_skip',False):
            self.assertGreaterEqual(sum(row['ipc_skipped'] for row in stats),2)
            self.assertTrue(any(row['metrics'].get('ipc_batch',{}).get('max_ms',0)>=6
                                for row in stats))


class FrameTests(SlaveFixture):
    def test_idle_and_delayed_call(self):
        r=self.runtime
        r.paused.set()
        self.assertTrue(r.blocked.wait(2))
        n=len(r.history)
        self.expect_skip=True
        time.sleep(.008)
        for _ in range(12):
            self.peer.command(7,0x01300000,bytes(2),4)
        self.assertEqual(n,len(r.history))
        r.paused.clear()
        wait_for(lambda:len(r.history)>n+1)
        self.assertEqual(r.history[n]['request_id'],r.history[n-1]['request_id']+1)

    def test_frame_split_and_atomic_feedback(self):
        p,r=self.peer,self.runtime
        p.configure(0,0x10000,0x20000)
        p.configure(3,0x10006,0x20006,(1,1))
        self.assertEqual(int.from_bytes(p.sdo(3,0x1c12,0),'little'),1)
        with self.assertRaises(ValueError):
            p.sdo(3,0x1c12,0,b'\0')
        self.assertEqual(int.from_bytes(p.sdo(0,0x1600,1),'little'),0x60400010)
        p.sdo(0,0x6081,0,bytes.fromhex('2a000000'))
        self.assertEqual(p.sdo(0,0x6081,0),bytes.fromhex('2a000000'))
        def current():
            items=r.history[-1]['devices']
            return [x['values'][0]['data'] if x['active'] else None for x in (items[0],items[3])]
        def read_sw():
            return p.command(10,0x20000,bytes(6))[:2]
        p.command(11,0x10000,b'\x06'+bytes(5)+b'\x01',2)
        wait_for(lambda:current()==['0600','01'])
        self.assertEqual([w for _,w in p.exchange((11,0x10000,b'\x07'+bytes(5)),(11,0x10006,b'\0'))],[1,1])
        wait_for(lambda:current()==['0700','00'])
        p.command(11,0x10000,b'\x06'+bytes(5))
        wait_for(lambda:current()==['0600','00'])
        p.command(11,0x10006,b'\x01')
        wait_for(lambda:current()==['0600','01'])
        self.assertEqual(read_sw(),b'\x21\x00')
        r.bad=True
        r.status=0x23
        time.sleep(.012)
        self.assertEqual(read_sw(),b'\x21\x00')
        r.bad=False
        wait_for(lambda:read_sw()==b'\x23\x00')
        p.state(0,2)
        wait_for(lambda:current()[0] is None)
        self.assertTrue(list((self.root/'pdo-mappings').glob('*.json')))

    def test_idle_ipc_does_not_refresh_esc_watchdog(self):
        p,r=self.peer,self.runtime
        for i,offset,sizes in [(0,0,None),(3,6,(1,1))]:
            p.write(i,0x400,(2498).to_bytes(2,'little'))  # 100 us per tick
            p.write(i,0x420,(800).to_bytes(2,'little'))   # 80 ms
            p.configure(i,0x10000+offset,0x20000+offset,sizes)
        p.command(11,0x10000,b'\x06'+bytes(5)+b'\x01',2)
        def values():
            return [r.history[-1]['devices'][i] for i in (0,3)]
        wait_for(lambda:all(x['active'] for x in values()))
        seq=[x['sequence'] for x in values()]
        n=len(r.history)
        wait_for(lambda:not any(x['active'] for x in values()),.5)
        self.assertGreater(len(r.history),n+1)
        self.assertEqual([x['sequence'] for x in values()],seq)
        for i in (0,3):
            self.assertEqual(p.read(i,0x130)[0]&31,0x14)

    def test_b7_pulse_between_snapshots_and_fresh_retry(self):
        p,r=self.peer,self.runtime
        p.configure(0,0x10000,0x20000)
        def write(cw):
            p.command(11,0x10000,cw.to_bytes(2,'little')+bytes(4))
        def observed():
            return [h['devices'][0]['values'][0]['data'] for h in r.history if h['devices'][0]['active']]
        write(0)
        wait_for(lambda:observed())
        r.paused.set()
        self.assertTrue(r.blocked.wait(2))
        write(128)
        write(0)
        count=len(observed())
        r.paused.clear()
        wait_for(lambda:len(observed())>=count+3)
        self.assertNotIn('8000',observed())
        write(128)
        wait_for(lambda:observed()[-1]=='8000')
        write(0)
        wait_for(lambda:observed()[-1]=='0000')
        samples=observed()
        self.assertEqual(sum(a=='0000' and b=='8000' for a,b in zip(samples,samples[1:])),1)

    def test_three_axes_share_one_generation_per_frame(self):
        p,r=self.peer,self.runtime
        for i in range(3):
            p.configure(i,0x10000+6*i,0x20000+6*i)
        p.configure(3,0x10012,0x20012,(1,1))
        expected=[6,7,15]
        payload=b''.join(cw.to_bytes(2,'little')+bytes(4) for cw in expected)+b'\x05'
        p.command(11,0x10000,payload,4)
        def latest():
            return [int.from_bytes(bytes.fromhex(item['values'][0]['data']),'little')
                    for item in r.history[-1]['devices'][:3] if item['active']]
        wait_for(lambda:latest()==expected)
        # A later partial write is insufficient for a new device image.
        seq=r.history[-1]['devices'][0]['sequence']
        p.exchange((11,0x10000,b'\x80\x00'))
        n=len(r.history)
        wait_for(lambda:len(r.history)>=n+2)
        self.assertEqual(latest(),expected)
        self.assertEqual(r.history[-1]['devices'][0]['sequence'],seq)
        # Repeating a complete frame updates its generation, not the schedule.
        p.command(11,0x10000,payload,4)
        wait_for(lambda:r.history[-1]['devices'][0]['sequence']==seq+1)
        r.alternate=True
        seen=set()
        def read_axes():
            replies=p.exchange(*[(10,0x20000+6*i,bytes(6)) for i in range(3)])
            self.assertEqual([w for _,w in replies],[1,1,1])
            states={v[:2] for v,_ in replies}
            self.assertEqual(len(states),1)
            seen.update(states)
            return len(seen)==2
        wait_for(read_axes)
        self.assertEqual(seen,{b'\x21\0',b'\x23\0'})
