"""Optional test port for an unmodified Motion Server TD-061 checkout.

Only the PDO boundary and the surrounding server session are test doubles.
No bus driver, server loop, network client, or motion server configuration.
"""
from types import SimpleNamespace as NS
import sys

sys.path.insert(0, "/td061")
from device.cmmt.profile import CMMTASDeviceProfile
from motion_server.handlers.command.homing import start_homing, update_homing_state


class Home:
    def __init__(self, row):
        rx = NS(controlword=15, mode_of_operation=row.mode, target_velocity=0,
                has_field=lambda field: field == "target_velocity")
        self.axis = NS(device_profile=object.__new__(CMMTASDeviceProfile), rxpdo=rx, txpdo=NS())
        self.rt = NS(slaves=[self.axis], pdo_feedback_cycle=0, pdo_command_boundary=0,
                     pdo_feedback_valid=True, pdo_feedback_commands=(),
                     logger=NS(status=lambda _: None), sync_velocity_command=lambda *_: None,
                     hold_axes=lambda *_: [self.axis.txpdo.actual_position],
                     standstill=NS(confirmed=lambda _: not self.axis.txpdo.statusword & 0x100))
        self.read(row)
        self.state = dict(motion_modes=[{1:"pp", 3:"pv", 6:"homing"}[row.mode]],
                          command_authority_owner=1, target_positions=[row.position])
        self.pending = start_homing({"axis": 0}, self.rt, self.state, {"id": 1})
        self.session = self.state["homing"]

    def read(self, row):
        tx = self.axis.txpdo
        tx.statusword, tx.mode_of_operation_display, tx.actual_position = row.sw, row.mode, row.position

    def command(self):
        rx = self.axis.rxpdo
        return rx.controlword, rx.mode_of_operation

    def consume(self, row):
        self.rt.pdo_feedback_commands = (self.command()[::-1],)
        self.rt.pdo_command_boundary += 1
        self.rt.pdo_feedback_cycle += 1
        self.read(row)
        if self.pending:
            if self.pending.poll() is not None:
                self.pending = None
        else:
            update_homing_state(self.rt, self.state)
        if not self.session["active"]:
            return self.session["state"]


def status_matrix(row_type):
    """Test statuses which a zero-offset production Homing cannot generate."""
    def sample(sw, mode=6):
        return row_type(sw | 0x27, 0, mode, 0)

    for bits in (0, 0x400, 0x1000, 0x1400, 0x2000, 0x2400, 0x3400):
        for ref in (0, 0x8000):
            ctrl = Home(sample(0, 1))
            for _ in range(12):
                ctrl.consume(sample(0x400, ctrl.command()[1]))
                if ctrl.session["state"] == "running":
                    break
            assert ctrl.session["state"] == "running"
            ctrl.session["start_time"] -= 1
            ctrl.consume(sample(0x1400, 1))  # PP Ack cannot complete Homing
            assert ctrl.command() == (31, 6)
            for _ in range(5):
                ctrl.consume(sample(bits | ref))
            if bits & 0x2000:
                assert ctrl.session["_result"] == "error"
                if not bits & 0x400:
                    assert ctrl.command()[1] == 6  # still moving
                for _ in range(5):
                    if ctrl.consume(sample(0x2400, ctrl.command()[1])) == "error":
                        break
                assert ctrl.session["state"] == "error"
            elif bits == 0x1400:
                assert ctrl.command() == (15, 1)
                assert ctrl.consume(sample(0, 1)) == "complete"
            else:
                assert ctrl.session["state"] == "running" and ctrl.command() == (31, 6)
    print("TD-061 status matrix: 14 combinations passed, including B13 priority")
