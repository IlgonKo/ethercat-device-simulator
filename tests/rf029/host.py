"""RF-029 offline host. Exercise late commands without changing product timing."""
from dataclasses import replace
from pathlib import Path
import time

from fmu_runtime_emulator.communication.wire import Frame, Kind
from fmu_runtime_emulator.configuration import load_instances
from fmu_runtime_emulator.host import Host
from fmu_runtime_emulator.simulation_runtime import Simulation


class DelayedRehome(Simulation):
    """Delay initial B4 release and later B4 starts while the network stays live."""

    def __init__(self, specs):
        super().__init__(specs)
        self.replay = {}
        self.pending = None
        self.started = set()
        self.stall_release = {"x", "r"}

    def advance(self, target, rows, publish):
        if target <= self.step:
            return False
        for i, name in enumerate(self.names):
            word, mode = rows[i][:2]
            if mode != 6 or not word & 16:
                if (name in self.stall_release and i in self.started
                        and self.outputs[name][0] & 0x3400 == 0x1400):
                    # Control/UDP clocks continue. Stall only the FMU worker
                    # before it processes B4 Low from the previous request.
                    self.stall_release.remove(name)
                    print(f"{name}: holding Step {self.step} for 180 ms at B4 release", flush=True)
                    time.sleep(.180)
                    return False
                self.started.discard(i)
            elif i not in self.started:
                self.started.add(i)
                if name in ("x", "r") and self.outputs[name][0] & 0x8000:
                    # Resend a real, old completion datagram. Fresh heartbeat
                    # images must continue to report the current idle state.
                    self.pending = i, self.step
                    self.resend(*self.replay[i])
                    time.sleep(.120)
                    return False  # reread the live input after the stall
                if name == "probe":
                    print(f"probe start at step {self.step+1}", flush=True)

        def deliver(values, step, elapsed):
            if self.pending:
                index, first = self.pending
                word, mode = rows[index][:2]
                sw = values[index][0]
                if mode != 6 or not word & 16 or sw & 0x2008:
                    raise AssertionError("Homing stopped before a new coordinate was applied")
                if sw & 0x3400 != 0x1400:
                    if step-first >= 50:
                        raise AssertionError("late Homing did not finish")
                    return True  # commit the FMU step, withhold intermediate images
                if step-first != 50:
                    raise AssertionError("wrong number of native Homing steps")
                print(f"{self.names[index]}: delayed 120 ms, replayed previous completion, "
                      "published only step 50", flush=True)
                self.pending = None
            return publish(values, step, elapsed)
        return super().advance(target, rows, deliver)


def main():
    x, r, c, *_ = load_instances("emulator/mixed.json")
    probe = replace(x, name="probe", artifact=Path("/probe.fmu"))
    with Host((x, r, c, probe), simulation=DelayedRehome) as host:
        host.open(("127.0.0.1", 17027))
        link = host.link
        host.sim.resend = link.send

        def record(peer, raw):
            frame = Frame.decode(raw)
            if frame.kind == Kind.MODEL_OUTPUTS:
                _, rows = link.outputs.unpack(frame)
                for i, (sw, mode, *_) in enumerate(rows):
                    if mode == 6 and sw & 0x3400 == 0x1400:
                        host.sim.replay[i] = peer, raw
            host.sim.resend(peer, raw)
        link.send = record
        host.serve()


if __name__ == "__main__":
    main()
