"""M3 shared object through a real drive mailbox and CPX mailbox."""
from dataclasses import replace

from device_profile_runtime.runtime import Runtime
from fmu_runtime_emulator.communication.runtime import Runtime as External
from .test_dtc_frames import SlaveFixture, wait_for


class TimeFrames(SlaveFixture):
    def create_runtime(self, config, store):
        self.host = External(config.interfaces, 71)
        self.addCleanup(self.host.close)
        return Runtime(replace(config, peer=self.host.open()), store)

    def ready(self):
        return self.runtime.client.state == 'READY'

    def test_shared_od_and_communication_failure(self):
        p, r, h = self.peer, self.runtime, self.host
        p.configure(0, 0x10000, 0x20000)
        p.configure(3, 0x10006, 0x20006, (1, 1))

        def value(i, sub):
            raw = p.sdo(i, 0x5f00, sub)
            self.assertEqual(len(raw), (1, 4, 4, 4, 4, 2)[sub])
            return int.from_bytes(raw, 'little')

        def write(i, sub, num):
            size = (1, 4, 4, 4, 4, 2)[sub]
            p.sdo(i, 0x5f00, sub, num.to_bytes(size, 'little'))

        for i in (0, 3):
            self.assertEqual([value(i, sub) for sub in range(6)], [5, 100, 100, 0, 0, 0])
            for sub in (0, 2, 3, 4, 5):
                with self.assertRaises(ValueError):
                    write(i, sub, 2)
        initial = ((0x40, 1, .001, 0.),)*3 + ((0, 1), (0, 0))
        self.assertTrue(h.publish(h.session, initial, 0, 0))
        h.cycle()
        wait_for(lambda: h.job is not None)
        self.assertEqual(value(3, 5), 1)
        with self.assertRaises(ValueError):
            write(3, 1, 100)
        h.finish(h.job, elapsed_us=2000000)
        wait_for(lambda: h.job is not None)
        h.finish(h.job, initial_rows=initial)
        wait_for(lambda: r.time.available == 70)
        self.assertEqual(value(0, 5), 2)
        for invalid in (0, 11, 80):
            with self.assertRaises(ValueError):
                write(3, 1, invalid)
        self.assertEqual(value(0, 1), 100)
        write(3, 1, 50)
        self.assertEqual(value(0, 1), 50)
        wait_for(lambda: h.latest and h.latest.step > 0)
        self.assertEqual(value(3, 2), 50)
        self.assertEqual(value(0, 5), 3)
        self.assertTrue(h.publish(h.session, initial, h.latest.step, 40))
        h.cycle()
        wait_for(lambda: value(3, 5) == 4)
        write(0, 1, 60)
        self.assertEqual(value(3, 1), 60)
        h.close()
        wait_for(lambda: r.comm_fault)
        self.assertFalse(r.model_fault)
        self.assertEqual(r.time.failure, 'WATCHDOG')
        self.assertEqual(value(3, 5), 5)
        self.assertEqual(value(0, 5), 5)
        self.assertEqual(p.sdo(3, 0x1001, 0), b'\0')
        with self.assertRaises(ValueError):
            write(0, 1, 50)
        p.command(10, 0x20000, bytes(7), 2)
