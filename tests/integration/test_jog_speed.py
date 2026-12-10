"""TD-006: real native FMUs, public SDO boundary and persistent parameters."""
import json
import math
import struct
import tempfile
import unittest
from functional_model.runtime.axis import Model
from functional_model.ipc.server import dispatch_request
from functional_model.storage.parameter_store import ParameterStore
from functional_model.storage.migrate import migrate_quick_stop


class JogSpeedTests(unittest.TestCase):
    def axis(self, mode='linear', identifier='axis'):
        m = Model(dict(slave_index=0, id=identifier, type='cia402-drive',
                       model=dict(type='f_kr_cmmt', mode=mode)))
        self.addCleanup(m.close)
        return m

    def write(self, m, sub, value):
        response = dispatch_request(m, dict(op='write', index=0x2186,
            subindex=sub, data=struct.pack('<f', value).hex()))
        self.assertEqual(response, {})

    def read(self, m, sub):
        response = dispatch_request(m, dict(op='read', index=0x2186, subindex=sub))
        return struct.unpack('<f', bytes.fromhex(response['data']))[0]

    def tick(self, m, cw=None, count=1):
        if cw is not None: m.adapter.od.write(0x6040, cw)
        for _ in range(count): m.adapter.step(.008)

    def enable(self, m):
        m.adapter.od.write(0x6060, -3)
        for cw in (0, 6, 7, 15): self.tick(m, cw)

    def velocity(self, m, expected):
        self.assertAlmostEqual(m.adapter.runner.get('actual_velocity'), expected, delta=1e-7)

    def test_float32_jog_speed_matches_signed_velocity_txpdo(self):
        m = self.axis()
        velocity_offset = 0
        for obj in m.adapter.profile.pdo_configuration.txpdo_objects():
            if (obj.index, obj.subindex) == (0x606C, 0):
                break
            velocity_offset += obj.byte_length
        else:
            self.fail('0x606C:00 is missing from the TxPDO')

        self.write(m, 2, .015)
        self.write(m, 5, .030)
        self.enable(m)
        for controlword, expected in ((0x081f, 15), (0x082f, -15),
                                      (0x101f, 30), (0x102f, -30)):
            with self.subTest(controlword=hex(controlword)):
                self.tick(m, controlword, 100)
                self.velocity(m, expected / 1000)
                payload = m.adapter.read_inputs()
                self.assertEqual(struct.unpack_from('<i', payload, velocity_offset)[0], expected)

    def test_defaults_low_high_both_variants_and_profile_velocity_independence(self):
        for mode, low, high, scale in [('linear',.01,.02,1),('rotary',10,20,math.pi/180)]:
            with self.subTest(mode=mode):
                m = self.axis(mode)
                for sub, expected in ((2,low),(5,high)):
                    self.assertIn((0x2186,sub),m.entries)
                    self.assertEqual(m.entries[0x2186,sub]['bits'],32)
                    self.assertEqual(m.entries[0x2186,sub]['access'],'rw')
                    self.assertFalse(m.entries[0x2186,sub]['rx'])
                    self.assertAlmostEqual(self.read(m,sub),expected,delta=1e-7)
                m.adapter.od.write(0x6081,1)  # PP speed cannot set Jog speed.
                self.enable(m);self.tick(m,0x81f,100);self.velocity(m,low*scale)
                self.tick(m,0x101f,100);self.velocity(m,high*scale)
                self.tick(m,0x102f,100);self.velocity(m,-high*scale)
                self.tick(m,15,100);self.velocity(m,0)

    def test_sdo_changes_latched_pair_until_next_jog_including_release_ramp(self):
        for mode, unit, scale in [('linear',.001,1),('rotary',1,math.pi/180)]:
            with self.subTest(mode=mode):
                m=self.axis(mode);self.enable(m);self.tick(m,0x81f,100)
                self.write(m,2,30*unit);self.write(m,5,40*unit)
                self.assertAlmostEqual(self.read(m,2),30*unit,delta=1e-7)
                self.tick(m,count=100);self.velocity(m,10*unit*scale)
                self.tick(m,0x101f,100);self.velocity(m,20*unit*scale)
                # Release starts a ramp; writes during the ramp are for next run.
                self.tick(m,15);self.write(m,2,35*unit)
                self.tick(m,count=100);self.velocity(m,0)
                self.tick(m,0x81f,100);self.velocity(m,35*unit*scale)
                self.tick(m,0x101f,100);self.velocity(m,40*unit*scale)

    def test_halt_disable_quick_stop_do_not_replay_old_jog_settings(self):
        for stop in (0x10f,0,0xb):
            with self.subTest(stop=stop):
                m=self.axis();self.enable(m);self.tick(m,0x81f,30)
                self.write(m,2,.03);self.tick(m,stop,100);self.velocity(m,0)
                # Clear then prepare and explicitly re-arm: no spontaneous replay.
                self.tick(m,0)
                for cw in (6,7,15):self.tick(m,cw)
                self.tick(m,count=10);self.velocity(m,0)
                self.tick(m,0x81f,30);self.velocity(m,.03)

    def test_malformed_sdo_aborts_without_fault_or_value_change(self):
        m=self.axis();before=self.read(m,2)
        for value in (-1,float('nan'),float('inf'),-float('inf')):
            result=dispatch_request(m,dict(op='write',index=0x2186,subindex=2,
                        data=struct.pack('<f',value).hex()))
            self.assertEqual(result['error']['kind'],'sdo_abort')
            self.assertEqual(result['error']['code'],0x06090030)
            self.assertEqual(self.read(m,2),before)
            self.assertEqual(m.fault_state.phase,'normal')
        result=dispatch_request(m,dict(op='write',index=0x2186,subindex=5,data='0100'))
        self.assertEqual(result['error']['kind'],'sdo_abort')
        self.write(m,2,.015);self.enable(m);self.tick(m,0x81f,30);self.velocity(m,.015)

    def test_zero_speed_and_axis_isolation(self):
        a,b=self.axis(identifier='a'),self.axis(identifier='b')
        self.write(a,2,0)
        for m in (a,b):self.enable(m);self.tick(m,0x81f,30)
        self.velocity(a,0);self.velocity(b,.01)
        self.write(a,2,.04);self.tick(a,count=30);self.velocity(a,0)
        self.tick(a,15,30);self.tick(a,0x81f,30);self.velocity(a,.04)
        self.velocity(b,.01)

    def test_save_command_reload_unsaved_changes_and_strict_old_schema(self):
        for mode,unit in [('linear',.001),('rotary',1)]:
            with self.subTest(mode=mode),tempfile.TemporaryDirectory() as tmp,ParameterStore(tmp) as store:
                m=self.axis(mode);m.store=store
                self.write(m,2,30*unit);self.write(m,5,40*unit)
                for sub,data in ((3,'0100'),(1,'01')):
                    self.assertEqual(dispatch_request(m,dict(op='write',index=0x2005,subindex=sub,data=data)),{})
                from tests.helpers.parameter_save import wait_save
                wait_save(m)
                self.write(m,2,99*unit)
                fresh=self.axis(mode);self.assertTrue(store.load(fresh))
                self.assertAlmostEqual(self.read(fresh,2),30*unit,delta=1e-7)
                self.enable(fresh);self.tick(fresh,0x81f,100)
                self.velocity(fresh,30*unit*(math.pi/180 if mode=='rotary' else 1))
                path=store.path(m);old=json.loads(path.read_text());old.pop('checksum')
                old['schema_version']=3
                for key in ('2186:02','2186:05'):old['values'].pop(key)
                old['checksum']=store.checksum(old);path.write_text(json.dumps(old));original=path.read_bytes()
                untouched=self.axis(mode)
                with self.assertRaisesRegex(ValueError,'incompatible'):store.load(untouched)
                self.assertEqual(path.read_bytes(),original)
                self.assertTrue(migrate_quick_stop(store,untouched))
                self.assertEqual(path.with_name(path.name+'.schema3.bak').read_bytes(),original)
                self.assertAlmostEqual(self.read(untouched,2),10*unit,delta=1e-7)
                self.assertAlmostEqual(self.read(untouched,5),20*unit,delta=1e-7)
                self.assertFalse(migrate_quick_stop(store,untouched))

    def test_corrupt_saved_jog_is_rejected_before_mutation(self):
        with tempfile.TemporaryDirectory() as tmp,ParameterStore(tmp) as store:
            m=self.axis();store.save(m);path=store.path(m)
            data=json.loads(path.read_text());data.pop('checksum')
            data['values']['2186:02']=struct.pack('<f',-1).hex()
            data['values']['6081:00']=(999).to_bytes(4,'little').hex()
            data['checksum']=store.checksum(data);path.write_text(json.dumps(data))
            before=m.adapter.od.read(0x6081)
            with self.assertRaisesRegex(ValueError,'Jog velocity'):store.load(m)
            self.assertEqual(m.adapter.od.read(0x6081),before)

    def test_speed_limit_clamps_selected_jog_speed(self):
        m=self.axis();self.write(m,5,.3);self.enable(m)
        self.tick(m,0x101f,40);self.velocity(m,.2)

    def test_unselected_legacy_path_remains_not_a_timed_two_phase_model(self):
        m=self.axis();m.adapter.od.write(0x6081,100);self.enable(m)
        self.tick(m,0x1f,40);self.velocity(m,.05)
        m.adapter.od.write(0x6081,200);self.tick(m,count=20);self.velocity(m,.05)
        self.tick(m,15,50);self.tick(m,0x1f,40);self.velocity(m,.1)

    def test_python_retained_model_uses_same_low_high_contract(self):
        from functional_model.cia402_drive.behaviour_model.f_kr_cmmt.servo_model import VirtualCiA402Servo
        m=self.axis();a=m.adapter
        legacy=VirtualCiA402Servo(device_profile=a.profile,od=a.od,units=a.units)
        a.od.write(0x6060,-3)
        def tick(cw,n=1):
            a.od.write(0x6040,cw)
            legacy.cycle_time=.008
            for _ in range(n):legacy.model_update()
        for cw in (6,7,15):tick(cw)
        tick(0x81f,50);self.assertAlmostEqual(legacy.actual_velocity,.01)
        self.write(m,2,.03);tick(0x81f,50);self.assertAlmostEqual(legacy.actual_velocity,.01)
        tick(15,50);tick(0x81f,50);self.assertAlmostEqual(legacy.actual_velocity,.03)


if __name__=='__main__':unittest.main()
