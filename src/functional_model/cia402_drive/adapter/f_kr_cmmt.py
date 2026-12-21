import os
from pathlib import Path
from functional_model.configuration import f_kr_fmu_filename
from functional_model.runtime.fmi.runner import Fmi3Runner
from functional_model.cia402_drive.behaviour_model.f_kr_cmmt.od_role_index import install_role_index
from .drive_od import DriveOD


class FKrCmmtAdapter(DriveOD):
    def __init__(self, profile, od=None, artifact=None, instance_name="f_kr_cmmt"):
        super().__init__(profile, od)
        install_role_index(self.od)
        mode = 'rotary' if profile.description.preset == 'rotary_deg' else 'linear'
        if artifact is None:
            folder = Path(os.environ.get('DEVICE_SIMULATOR_FMU_DIR', Path(__file__).resolve().parents[4] / 'model_artifacts'))
            artifact = folder / f_kr_fmu_filename(mode)
        self._last_reset = int(self.od.read_role('device_reset_command'))
        self._last_csp_target = self.od.read(0x607A)
        signature = {name: (kind, 'input') for name, kind, _, _ in INPUTS}
        signature.update({name: (kind, 'output') for name, kind in OUTPUTS})
        self.runner = Fmi3Runner(artifact, signature, instance_name, initial_values=self._inputs())
        if self.runner.variables['actual_position'].unit != ('rad' if mode == 'rotary' else 'm'):
            self.runner.close()
            raise ValueError('F-KR FMU physical dimension does not match axis mode')
        self.od.write_internal(0x6061, self.runner.get('mode_display'))

    def _inputs(self):
        values = {}
        for name, kind, index, sub in INPUTS:
            value = self.units.read(index, sub)
            if index == 0x2186: self.validate_jog_velocity(value)
            if kind == 'Float64':
                value = value / 1000 if name == 'position_window_time' else value * self.angular_scale
                if name in ('positive_velocity_limit', 'negative_velocity_limit'): value = abs(value)
            else:
                value = int(value)
            values[name] = value
        return values

    def _od_commands(self):
        reset = int(self.od.read_role('device_reset_command'))
        if reset == 1 and reset != self._last_reset:
            position = self.od.read(0x6064)
            self.od.reset_non_pdo_configuration()
            self.od.reset_pdo_values()
            for sub in (2, 5):
                self.od.write_internal(0x2186, self.od.definition(0x2186, sub).default, sub)
            self.od.write_internal(0x607A, position)
            self.od.write_internal(0x6064, position)
        self._last_reset = reset

    def deactivate(self):
        # A valid disable step cancels accepted motion; no wall-time catch-up.
        self.od.write_internal(0x6040, 0)
        self.step(.001)

    def step(self, dt):
        self._od_commands()
        before_status = self.od.read(0x6041)
        before_mode = self.od.read(0x6061)
        target = self.od.read(0x607A)
        for name, value in self._inputs().items():
            self.runner.set(name, value)
        self.runner.step(dt)
        status = self.runner.get('status_word')
        mode = self.runner.get('mode_display')
        position = self.runner.get('actual_position') / self.angular_scale
        velocity = self.runner.get('actual_velocity') / self.angular_scale
        # Unit conversion rejects nonfinite feedback; PDO/SDO encoding checks raw range.
        self.units.write(0x6064, position)
        self.units.write(0x606C, velocity)
        self.od.write_internal(0x6041, status)
        self.od.write_internal(0x6061, mode)
        # Clear the target once on Homing completion. B15 can stay set after
        # releasing Start, and B12 in PP is a set-point acknowledgement.
        was_complete = before_mode == 6 and (before_status & 0x3400) == 0x1400
        if mode == 6 and (status & 0x3400) == 0x1400 and not was_complete:
            self.od.write_internal(0x607A, 0)
        if mode == 8 and (status & 0x6f) == 0x27:
            if target != self._last_csp_target:
                if not before_status & 0x8000:
                    self.od.write_internal(0x607A, self._last_csp_target)
                elif not self.od.read(0x607D, 1) <= target <= self.od.read(0x607D, 2):
                    self.od.write_internal(0x607A, self.od.read(0x6064))
                self._last_csp_target = self.od.read(0x607A)


    def close(self): self.runner.close()


INPUTS = (
    ('control_word', 'UInt16', 0x6040, 0), ('mode_request', 'Int8', 0x6060, 0),
    ('quick_stop_mode', 'Int16', 0x605A, 0), ('target_position', 'Float64', 0x607A, 0),
    ('target_velocity', 'Float64', 0x60FF, 0), ('profile_velocity', 'Float64', 0x6081, 0),
    ('profile_acceleration', 'Float64', 0x6083, 0), ('profile_deceleration', 'Float64', 0x6084, 0),
    ('quick_stop_deceleration', 'Float64', 0x6085, 0), ('software_position_limit_min', 'Float64', 0x607D, 1),
    ('software_position_limit_max', 'Float64', 0x607D, 2), ('positive_velocity_limit', 'Float64', 0x607F, 0),
    ('negative_velocity_limit', 'Float64', 0x2183, 12), ('position_window', 'Float64', 0x6067, 0),
    ('position_window_time', 'Float64', 0x6068, 0),
    ('jog_low_velocity', 'Float64', 0x2186, 2), ('jog_high_velocity', 'Float64', 0x2186, 5),
)
OUTPUTS = (('status_word', 'UInt16'), ('mode_display', 'Int8'),
           ('actual_position', 'Float64'), ('actual_velocity', 'Float64'))
