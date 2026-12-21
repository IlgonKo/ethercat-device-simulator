import json
from pathlib import Path
import tempfile
import time
import unittest

from device_profile_runtime.configuration import parse
from device_profile_runtime.devices import Devices, ProfileStore
from functional_model.configuration import read_env
from functional_model.ipc.server import dispatch_request

EXAMPLE = Path(__file__).resolve().parents[2] / 'dtc/.env.example'


class DeviceTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.env = read_env(EXAMPLE)
        self.env['DEVICE_SIMULATOR_STATE_DIR'] = str(self.root)
        self.config = parse(self.env, self.root)
        self.store = ProfileStore(self.root)
        self.store.__enter__()
        self.addCleanup(self.store.__exit__, None, None, None)

    def open(self):
        devices = Devices(self.config, self.store)
        self.addCleanup(devices.close)
        return devices

    def test_m3_layout(self):
        fleet = self.open()
        fleet.generate(self.root/'gen')
        self.assertEqual(json.loads((self.root/'gen/contract.json').read_text()), fleet.describe())
        for d in self.config.devices:
            self.assertNotIn('model', d)
        self.assertEqual(len(self.config.interfaces), 5)
        self.assertEqual(fleet.describe()['devices'][-1]['contract']['rx_size'], 1)
        self.assertEqual(self.config.ipc_us, 2000)
        self.assertEqual(fleet.devices[0].adapter.od.read(0x6041), 0x40)

    def test_ipc_period_default_and_override(self):
        key = 'DEVICE_SIMULATOR_IPC_PERIOD_US'
        self.env.pop(key)
        self.config = parse(self.env, self.root)
        self.assertEqual(self.open().describe()['ipc_period_us'], 2000)
        for period in (1000, 4000):
            with self.subTest(period=period):
                self.env[key] = str(period)
                self.assertEqual(parse(self.env, self.root).ipc_us, period)

    def test_reject_bad_settings(self):
        with self.assertRaises(ValueError):
            parse(dict(self.env,KICKCAT_INTERFACE='--offline'), self.root)
        for key, value in [('AXIS_MODELS','0:f_kr_cmmt'), ('MODEL_PORT','0'),
                           ('IPC_PERIOD_US','0'), ('IPC_PERIOD_US',''),
                           ('AXIS_MODES','0:a,1:linear,2:linear'),
                           ('IO_io0_BINDINGS','1:DO:0=loader1.extended'),
                           ('IO_io0_BINDINGS','1:DO:0=virtual-axis-0.extend'),
                           ('IO_io0_BINDINGS','1:DO:0=a.extend,1:DO:0=b.extend')]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                parse(dict(self.env, **{'DEVICE_SIMULATOR_'+key: value}), self.root)

    def test_profile_storage(self):
        fleet = self.open()
        def sdo(i, idx, sub=0, data=None):
            request = dict(slave_index=i, index=idx, subindex=sub, op='read')
            if data is not None:
                request.update(op='write', data=data)
            return dispatch_request(fleet, request)
        self.assertIn('error', sdo(0, 0x6041, data='0000'))
        self.assertEqual(sdo(0, 0x6081, data='2a000000'), {})
        self.assertNotEqual(sdo(1, 0x6081), sdo(0, 0x6081))
        self.assertEqual(sdo(0, 0x2005, 3, '0100'), {})
        self.assertEqual(sdo(0, 0x2005, 1, '01'), {})
        end = time.monotonic()+2
        while sdo(0, 0x2005, 2)['data'] == '01' and time.monotonic()<end:
            time.sleep(.001)
        self.assertEqual(sdo(0, 0x2005, 2)['data'], '02')
        self.assertEqual(sdo(0, 0x2005, 1, '00'), {})
        restored = self.open()
        self.assertEqual(restored.devices[0].adapter.od.read(0x6081), 42)
        saved = json.loads((self.root/'virtual-axis-0.json').read_text())
        self.assertEqual(saved['identity'],dict(name='virtual-axis-0',profile='cia402-drive',mode='linear'))
        self.config.devices[0]['mode'] = 'rotary'
        with self.assertRaises(ValueError):
            self.open()
