"""Profile-only devices and local services available before external startup."""
from pathlib import Path
import json

from device_descriptions.cmmt_as.description import CmmtAsDescription
from device_descriptions.fixture import write_fixture
from functional_model.cia402_drive.adapter.drive_od import DriveOD
from functional_model.cia402_drive.profile.profile import CiA402DriveProfile
from functional_model.remote_io.station import Station
from functional_model.runtime.axis import Model
from functional_model.storage.parameter_store import ParameterStore


class ProfileStore(ParameterStore):
    @staticmethod
    def schema_version(model):
        return 1

    def identity(self, model):
        device = model.device
        return dict(profile=device['type'], name=device['id'], mode=device['mode'])


class Devices:
    """A single OD per axis. CPX wire OD and PDO maps stay in the Slave."""

    def __init__(self, config, store):
        self.config = config
        self.devices = []
        missing = []
        try:
            for device in config.devices:
                if device['type'] == 'cpx-ap-i-ec':
                    self.devices.append(Station(device))
                    continue
                profile = CiA402DriveProfile(CmmtAsDescription(device['mode']))
                adapter = DriveOD(profile)
                adapter.od.write_internal(0x6041, 0x0040)
                axis = Model(device, adapter=adapter)
                self.devices.append(axis)
                axis.store = store
                if not store.load(axis):
                    missing.append(axis)
            for axis in missing:
                store.save(axis)
        except Exception:
            Devices.close(self)
            raise

    def close(self):
        for device in reversed(self.devices):
            device.close()

    def describe(self):
        return dict(protocol=2, runtime='dtc', ipc_period_us=self.config.ipc_us,
                    devices=[dict(device=d.device, contract=d.describe()) for d in self.devices])

    def generate(self, folder):
        folder = Path(folder).resolve()
        paths = []
        spec = self.describe()
        for i, item in enumerate(spec['devices']):
            dest = folder / str(i)
            write_fixture(item['contract'], dest)
            paths.append(str(dest / 'cmmt.json'))
        (folder / 'cmmt.json').write_text(json.dumps(dict(slaves=paths)))
        (folder / 'contract.json').write_text(json.dumps(spec))

    def dispatch(self, request):
        op = request['op']
        if op == 'describe':
            return self.describe()
        if op not in ('read', 'write'):
            raise ValueError('Invalid device request')
        i = request.get('slave_index')
        if type(i) is not int or not 0 <= i < len(self.devices):
            raise ValueError('Invalid slave_index')
        return self.devices[i].dispatch(request)
