"""RF-030: bind once across all stations, exchange one complete model image."""
from pathlib import Path
import tempfile
import unittest

from device_profile_runtime.communication import CYLINDER, DELAY
from device_profile_runtime.configuration import parse
from device_profile_runtime.runtime import Runtime
from functional_model.configuration import read_env
from tests.m3.support import Link
from .io_peer import OUT, TwoStations
from .test_dtc_frames import wait_for


EXAMPLE = Path(__file__).resolve().parents[2] / 'dtc/remote-io.env.example'
A, B = ('DEVICE_SIMULATOR_IO_' + station + '_BINDINGS' for station in ('io0', 'io1'))


class BindingTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.env = read_env(EXAMPLE)

    def config(self, first='', second=''):
        return parse({**self.env, A: first, B: second}, self.root)

    def test_each_missing_command_is_named(self):
        for bindings, absent in (
            ('2:DO:0=c.extend', ('retract',)),
            ('2:DO:0=c.retract', ('extend',)),
            ('1:DI:0=c.extended', ('extend', 'retract')),
            ('1:DI:1=c.retracted', ('extend', 'retract')),
            ('3:AI:0=c.feedback', ('command',)),
        ):
            with self.subTest(bindings=bindings):
                with self.assertRaises(ValueError) as caught:
                    self.config(bindings)
                for signal in absent:
                    self.assertIn('c.' + signal, str(caught.exception))

    def test_missing_signals_are_reported_per_instance(self):
        with self.assertRaises(ValueError) as caught:
            self.config('2:DO:0=left.extend,3:AI:2=d.feedback', '2:DO:0=right.retract')
        for signal in ('left.retract', 'right.extend', 'd.command'):
            self.assertIn(signal, str(caught.exception))

    def test_duplicate_or_wrong_channel_rejected_across_stations(self):
        for extra in ('2:DO:1=c.extend', '1:DI:1=c.extend', '3:AO:1=c.command',
                      '2:DO:0=c.extend', '2:DO:8=c.extend'):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                self.config('2:DO:0=c.extend', '2:DO:0=c.retract,' + extra)

    def test_cross_station_inputs_optional_outputs(self):
        for sensors in ('', ',1:DI:0=c.extended', ',1:DI:1=c.retracted'):
            cfg = self.config('2:DO:1=c.retract' + sensors, '2:DO:1=c.extend,3:AO:3=d.command')
            self.assertEqual(cfg.interfaces, (('c', CYLINDER), ('d', DELAY)))
        self.assertEqual(self.config().interfaces, ())
        del self.env[A], self.env[B]
        self.assertEqual(parse(self.env, self.root).interfaces, ())


class ProjectionTests(unittest.TestCase):
    def open_bus(self, **overrides):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        cfg = parse({**read_env(EXAMPLE), **overrides}, root)
        self.link = Link(cfg.interfaces)
        self.rt = Runtime(cfg, None, client=self.link.c, target_step=lambda image: image.step + 1)
        self.addCleanup(self.rt.close)
        self.link.join()
        self.link.start()
        self.assertEqual(len(self.rt.profiles), 2)

    def snapshot(self, first, second, active=(True, True)):
        seq = self.rt.request_id + 1
        devices = []
        for i, (profile, (digital, analog)) in enumerate(zip(self.rt.profiles, (first, second))):
            values = []
            for (index, sub), entry in profile.rx.items():
                if index == 0x7020:
                    raw = bytes([(digital >> (sub - 1)) & 1])
                elif entry['bits'] == 16:
                    raw = analog[sub - 1].to_bytes(2, 'little', signed=True)
                else:
                    raw = b'\x01'  # AIO supply control stays outside the model
                values.append(dict(index=index, subindex=sub, data=raw.hex()))
            devices.append(dict(slave_index=i, sequence=seq, values=values, active=active[i]))
        return dict(op='snapshot', session='io', request_id=seq, devices=devices)

    def send(self, request):
        response = self.rt.dispatch(request)
        self.assertIn('devices', response)
        self.link.to_r()
        return self.link.r.latest.rows

    def publish(self, rows):
        r = self.link.r
        self.assertTrue(r.publish(r.session, rows, r.latest.step, r.latest.step))
        r.cycle()
        self.link.to_c()

    def test_raw_channel_routing_and_station_independence(self):
        self.open_bus()
        self.assertEqual(self.rt.config.interfaces, (
            ('cylinder0', CYLINDER), ('cylinder1', CYLINDER),
            ('analog0', DELAY), ('analog1', DELAY)))
        a = (0xfd, [-32768, 21, 22, 23])
        b = (0x03, [30, 32767, 32, 33])
        self.assertEqual(self.send(self.snapshot(a, b)), ((1, 1), (1, 0), (-32768,), (32767,)))
        self.publish(((1, 0), (0, 1), (-32768,), (32767,)))
        self.assertEqual(self.send(self.snapshot(a, b, (False, True))),
                         ((0, 1), (1, 0), (0,), (32767,)))
        first, second = self.rt.profiles
        self.assertFalse(first.active)
        self.assertEqual(first.tx[0x6010, 1], '01')
        self.assertEqual(first.tx[0x6010, 2], '01')
        self.assertEqual(second.tx[0x6010, 1], '00')
        self.assertEqual(second.tx[0x6010, 2], '00')
        self.assertEqual(first.tx[0x6030, 2], 'ff7f')
        self.assertEqual(second.tx[0x6030, 1], '0080')
        self.assertEqual(second.values[0x7030, 4], 33)
        self.assertEqual(first.tx[0x6030, 4], '0000')
        self.assertEqual(self.send(self.snapshot(a, b, (True, False))),
                         ((1, 0), (0, 0), (-32768,), (0,)))
        before = first.values.copy()
        bad = self.snapshot(b, a)
        bad['devices'][1]['values'].pop()
        self.assertIn('error', self.rt.dispatch(bad))
        self.assertEqual(first.values, before)

    def test_unbound_outputs_stay_at_defaults(self):
        self.open_bus(**{A: '2:DO:0=c.extend,3:AO:1=d.command', B: '2:DO:1=c.retract'})
        item = (0xff, [0, -7, 0, 0])
        self.assertEqual(self.send(self.snapshot(item, item)), ((1, 1), (-7,)))
        self.publish(((1, 1), (1234,)))
        self.send(self.snapshot(item, item))
        for station in self.rt.profiles:
            self.assertTrue(all(int(raw, 16) == 0 for raw in station.tx.values()))

    def test_model_failure_keeps_last_feedback(self):
        self.open_bus()
        item = (1, [0] * 4)
        self.send(self.snapshot(item, item))
        self.publish(((0, 1), (1, 0), (-40,), (30,)))
        self.send(self.snapshot(item, item))
        saved = [station.tx.copy() for station in self.rt.profiles]
        self.assertEqual(saved[0][0x6030, 2], '1e00')
        self.link.r.fail(self.link.r.session, 42)
        self.link.to_c()
        self.assertIn('devices', self.rt.dispatch(self.snapshot(item, item)))
        self.assertTrue(self.rt.model_fault)
        self.assertFalse(self.rt.comm_fault)
        self.assertEqual(len(self.rt.diagnostics), 1)
        self.assertEqual([s.tx for s in self.rt.profiles], saved)


class StationFrames(TwoStations):
    def test_fixed_od_mapping_and_read_only_assignments(self):
        p = self.peer
        for i in range(2):
            for assignment, maps in ((0x1c12, (0x1602, 0x1603)), (0x1c13, (0x1a01, 0x1a03))):
                self.assertEqual(p.sdo(i, assignment, 0), b'\x02')
                for sub, index in enumerate(maps, start=1):
                    self.assertEqual(p.sdo(i, assignment, sub), index.to_bytes(2, 'little'))
            p.state(i, 2)
            for index in (0x1c12, 0x1c13, 0x1602, 0x1a03):
                original = p.sdo(i, index, 0)
                with self.assertRaises(ValueError):
                    p.sdo(i, index, 0, b'\0')
                self.assertEqual(p.sdo(i, index, 0), original)
            self.assertEqual(p.sdo(i, 0x1001, 0), b'\0')

    def test_only_fresh_full_write_reactivates_station(self):
        def current():
            return self.runtime.history[-1]['devices']
        self.write_station(0, 1, -1234)
        self.write_station(1, 2, 4567)
        wait_for(lambda: all(item['active'] for item in current()))
        first, other = current()
        self.peer.state(0, 4)
        wait_for(lambda: not current()[0]['active'])
        self.assertEqual(current()[1], other)
        # SAFE-OP traffic may authorize the state transition. It must not
        # revive a stale command when the station enters OP.
        self.write_station(0, 3, 7000)
        self.peer.state(0, 8)
        start = len(self.runtime.history)
        self.read_stations()
        # A single byte updates only the DO area, not the full 10-byte image.
        self.peer.exchange((11, OUT, b'\x01'))
        self.write_station(1, 1, 321)
        wait_for(lambda: len(self.runtime.history) >= start+4)
        for snapshot in self.runtime.history[start:]:
            a, b = snapshot['devices']
            self.assertFalse(a['active'])
            self.assertEqual(a['sequence'], first['sequence'])
            self.assertTrue(b['active'])
        self.assertGreater(current()[1]['sequence'], other['sequence'])
        self.write_station(0, 2, -321)
        wait_for(lambda: current()[0]['active'])
        self.assertEqual(current()[0]['sequence'], first['sequence']+1)
        words = {(e['index'], e['subindex']): e['data'] for e in current()[0]['values']}
        self.assertEqual(words[0x7020, 1], '00')
        self.assertEqual(words[0x7020, 2], '01')
        self.assertEqual(words[0x7030, 1], 'bffe')
