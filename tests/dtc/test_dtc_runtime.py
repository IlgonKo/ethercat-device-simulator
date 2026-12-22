"""RF-028 batch and RF-026 packet contract with a deterministic clock."""
from pathlib import Path
import tempfile
import unittest

from device_profile_runtime.configuration import parse
from device_profile_runtime.devices import ProfileStore
from device_profile_runtime.runtime import Runtime
from functional_model.configuration import read_env
from functional_model.ipc.server import dispatch_request
from tests.m3.support import Link, DEMO, R
from .test_dtc_devices import EXAMPLE


class BatchTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        config = parse(read_env(EXAMPLE),root)
        self.assertEqual(config.interfaces,DEMO)
        store = self.enterContext(ProfileStore(root))
        link = self.link = Link(DEMO,limit=110)
        self.rt = Runtime(config, store, client=link.c, target_step=lambda image: image.step+1)
        self.addCleanup(self.rt.close)
        self.drive = self.rt.profiles[0]
        self.io = self.rt.profiles[3]
        self.req = 0
        link.c.connect(R)

    def make(self, seq=None, cw=6, target=1000, output=1):
        self.req+=1
        if seq is None:
            seq=self.req
        items = []
        for i,p in enumerate(self.rt.profiles):
            if i==3:
                data = {k: int(bool(output & (1<<n))) for n,k in enumerate(p.rx)}
            else:
                data = {(0x6040,0):cw, (0x607A,0):target}
            values = [dict(index=k[0],subindex=k[1],data=v.to_bytes((p.rx[k]['bits']+7)//8,'little').hex())
                      for k,v in data.items()]
            items.append(dict(slave_index=i,sequence=seq,active=True,values=values))
        return dict(op='snapshot',session='abc',request_id=self.req,devices=items)

    def send(self, **kw):
        result=self.rt.dispatch(self.make(**kw))
        self.assertIn('devices', result)
        self.link.to_r()
        return result

    def join(self):
        self.link.to_r()
        self.link.to_c()

    def test_udp_gating_fragmentation_and_sdos(self):
        link = self.link
        self.send()
        link.to_c()
        self.assertEqual(link.c.state,'READY')
        self.send()
        self.assertEqual(link.c.wd,0)
        link.initial()
        request = self.make()
        self.rt.dispatch(request)
        self.assertGreater(len(link.up),1)
        link.to_r()
        self.assertEqual(link.r.seen_wd,1)
        self.send(seq=self.req)
        self.assertEqual(link.r.seen_wd,2)
        self.assertIn('error', self.rt.dispatch(request))
        request = self.make(target=400)
        request['devices'][-1]['values'].pop()
        self.assertIn('error', self.rt.dispatch(request))
        self.assertEqual(self.drive.od.read(0x607A),1000)
        sdo = dict(slave_index=0,index=0x607A,subindex=0)
        self.assertEqual(dispatch_request(self.rt,dict(sdo,op='write',rx_sequence=5,data='2a000000')), {})
        self.assertEqual(dispatch_request(self.rt,dict(sdo,op='read')), {'data':'2a000000'})
        self.assertEqual((link.c.wd, self.rt.sent,len(link.up)),(2,2,0))
        self.send(seq=5)
        self.assertEqual(self.drive.od.read(0x607A),42)
        self.send(seq=6)
        self.assertEqual(self.drive.od.read(0x607A),1000)
        self.assertEqual(link.c.wd,4)
        self.assertIsNone(link.r.latest)
        self.assertEqual(self.drive.od.read(0x6041) & 0x6f,0x40)

    def test_step_image_and_io(self):
        link=self.link
        self.join()
        link.initial()
        self.send()
        link.start()
        self.send()
        image=link.r.latest
        self.assertEqual(image.rows[0][0],6)
        self.assertAlmostEqual(image.rows[0][3],.001)
        self.assertEqual(image.rows[3:],((1,0),(0,0)))
        self.assertEqual(image.step,1)
        def publish(step,value,sw):
            model = ((sw,1,value,0.02),)*3 + ((1,0),(0,1))
            self.assertTrue(link.r.publish(link.r.session, model,step,42))
            link.r.cycle()
            link.to_c()
        publish(1,.02,0x27)
        self.send()
        self.assertEqual(self.drive.od.read(0x6041),0x27)
        self.assertEqual(self.drive.od.read(0x6064),20000)
        self.assertEqual(self.io.tx[self.io.links['loader1','extended']],'01')
        # A malformed final axis must not update the first axis or CPX.
        model=((0x23,1,.09,.01),)*2+((0x21,1,1e30,.01),)+((0,1),(1,0))
        self.assertTrue(link.r.publish(link.r.session,model,2,50))
        link.r.cycle()
        link.to_c()
        self.send()
        self.assertEqual(self.drive.od.read(0x6064),20000)
        self.assertEqual(self.io.tx[self.io.links['loader1','extended']],'01')
        req=self.make()
        req['devices'][3]['active']=False
        self.rt.dispatch(req)
        link.to_r()
        self.assertEqual(link.r.latest.rows[3:],((0,0),(0,0)))

    def test_ipc_stall_and_new_session(self):
        link=self.link
        self.join()
        link.initial()
        self.send()
        link.start()
        self.send()
        self.assertIsNotNone(link.r.latest)
        link.r.cycle()
        link.to_c()
        old=link.c.session
        link.advance(499)
        self.assertEqual(link.r.session,old)
        link.advance(1)
        self.assertEqual((link.r.fault,link.c.fault),('WATCHDOG','WATCHDOG'))
        self.send(cw=128)
        self.assertEqual(self.drive.od.read(0x6041)&0x146f,8)
        self.assertEqual(self.drive.od.read(0x6064),1000000)
        self.assertEqual(self.rt.diagnostics[0].value['detail'],'WATCHDOG')
        self.assertFalse(self.rt.diagnostics[0].value['context']['feedback_valid'])
        link.advance(1000)
        self.join()
        self.assertNotEqual(link.c.session,old)
        self.send(cw=0)
        self.assertEqual(link.c.wd,0)
        link.initial()
        self.send(cw=0)
        self.assertEqual(link.c.wd,1)
        self.assertEqual(self.drive.od.read(0x6041)&0x146f,8)
        self.assertIsNone(link.r.latest)

    def test_missing_and_manual_reset(self):
        link=self.link
        self.join()
        link.initial()
        self.send()
        link.start()
        resets, previous = 0, False
        for sequence,cw in ((2,0),(4,0),(5,0),(6,128),(7,128),(8,0)):
            # seq 3 contained a Reset that ended before the next IPC.
            self.send(seq=sequence,cw=cw)
            image=link.r.latest
            high=bool(image.rows[0][0]&128)
            resets+=int(high and not previous)
            previous=high
            sw=0x40 if resets else 8
            model=((sw,1,0.,0.),)*3 + ((0,0),)*2
            self.assertTrue(link.r.publish(link.r.session,model,image.step,42))
            link.r.cycle()
            link.to_c()
            self.send(seq=sequence,cw=cw)
            self.assertEqual(self.drive.od.read(0x6041)&8,8 if sequence<6 else 0)
        self.assertEqual(resets,1)

    def test_io_only_batch_with_signed_analog_and_unbound_channels(self):
        with tempfile.TemporaryDirectory() as folder:
            env=read_env(EXAMPLE)
            for k in ('AXIS_NAMES','AXIS_MODES'):
                del env['DEVICE_SIMULATOR_'+k]
            env['DEVICE_SIMULATOR_BUS']='0:io:cpx_ap_i_ec:io0,1:io:cpx_ap_i_ec:io1'
            env['DEVICE_SIMULATOR_IO_io0_MODULES']='1:AIO:4:4'
            env['DEVICE_SIMULATOR_IO_io1_MODULES']='1:AIO:4:4'
            env['DEVICE_SIMULATOR_IO_io0_BINDINGS']='1:AO:0=delay.command'
            env['DEVICE_SIMULATOR_IO_io1_BINDINGS']='1:AI:1=delay.feedback'
            cfg=parse(env,Path(folder))
            link=Link(cfg.interfaces)
            rt=Runtime(cfg,None,client=link.c,target_step=lambda image: image.step)
            self.addCleanup(rt.close)
            link.join()
            link.start()
            items=[]
            for i,station in enumerate(rt.profiles):
                values=[]
                for k,e in station.rx.items():
                    value=-321 if station.links.get(('delay','command'))==k else 0
                    data=value.to_bytes((e['bits']+7)//8,'little',signed=True)
                    values.append(dict(index=k[0],subindex=k[1],data=data.hex()))
                items.append(dict(slave_index=i,sequence=1,active=True,values=values))
            result=rt.dispatch(dict(op='snapshot',session='IO',request_id=1,devices=items))
            self.assertEqual(len(result['devices']),2)
            link.to_r()
            self.assertEqual(link.r.latest.rows,((-321,),))
            self.assertEqual(rt.profiles[1].tx[rt.profiles[1].links['delay','feedback']],'ffff')
