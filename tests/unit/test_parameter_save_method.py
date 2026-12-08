"""TD-007 deterministic busy/error tests using real OD, adapter and native FMU."""
import errno
import json
import os
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from functional_model.runtime.axis import Model
from functional_model.storage.parameter_store import ParameterStore
from functional_model.ipc.server import dispatch_request
from tests.helpers.parameter_save import wait_save


class SaveMethodTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.store = ParameterStore(self.tmp.name).__enter__()
        self.addCleanup(self.store.__exit__, None, None, None)
        self.m = self.axis()
        self.store.save(self.m)

    def axis(self, kind='f_kr_cmmt', identifier='axis'):
        config=dict(type=kind,mode='linear')
        if kind=='copley_drive_sim':
            folder=Path(os.environ.get('DEVICE_SIMULATOR_FMU_DIR',Path(__file__).resolve().parents[2]/'model_artifacts'))
            config['artifact']=str(folder/'CopleyDriveSim-linux.fmu')
        m=Model(dict(slave_index=0,id=identifier,type='cia402-drive',model=config))
        m.store=self.store;self.addCleanup(m.close)
        return m

    def write(self, sub, value, m=None):
        m=m or self.m
        return dispatch_request(m,dict(op='write',index=0x2005,subindex=sub,
            data=value.to_bytes(1 if sub==1 else 2,'little').hex()))

    def read(self, sub, m=None):
        return int.from_bytes(bytes.fromhex(dispatch_request(m or self.m,
            dict(op='read',index=0x2005,subindex=sub))['data']),'little')

    def start(self, m=None):
        self.assertEqual(self.write(3,1,m),{})
        self.assertEqual(self.write(1,1,m),{})

    def test_first_and_consecutive_save_end_until_explicit_reset_both_models(self):
        for m in (self.m,self.axis('copley_drive_sim','copley')):
            with self.subTest(model=m.device['model']['type']):
                for _ in range(2):
                    self.start(m);wait_save(m)
                    self.assertEqual([self.read(s,m) for s in range(1,6)],[1,2,1,0,1])
                    for _ in range(3):
                        m.dispatch({'op':'idle'});m.adapter.step(.008)
                        self.assertEqual(self.read(2,m),2)
                    self.assertEqual(self.write(1,0,m),{})
                    self.assertEqual([self.read(s,m) for s in (1,2,4,5)],[0,0,0,0])

    def test_busy_reset_and_selection_aborted_repeat_start_no_duplicate(self):
        entered,release=threading.Event(),threading.Event();calls=[]
        original=self.store.write_snapshot
        def slow(identifier,payload):
            calls.append(payload);entered.set()
            if not release.wait(3):raise TimeoutError('test gate')
            original(identifier,payload)
        with patch.object(self.store,'write_snapshot',side_effect=slow):
            try:
                self.start();self.assertTrue(entered.wait(1))
                for _ in range(4):
                    self.assertEqual(self.read(2),1)
                    self.assertEqual(self.write(1,1),{})
                    rejected=self.write(1,0)
                    self.assertEqual(rejected['error']['code'],0x08000000)
                    self.assertEqual(self.read(1),1)
                self.assertEqual(self.write(3,1)['error']['code'],0x08000000)
                self.m.dispatch({'op':'idle'})
                self.assertEqual(self.m.fault_state.phase,'normal')
                self.assertEqual(len(calls),1)
            finally:release.set()
            wait_save(self.m)
            for _ in range(4):self.assertEqual(self.write(1,1),{})
            self.assertEqual(len(calls),1);self.assertEqual(self.read(2),2)

    def test_snapshot_is_captured_before_worker_and_terminal_result_latches(self):
        entered,release=threading.Event(),threading.Event();original=self.store.write_snapshot
        self.m.adapter.od.write(0x6081,1234)
        def slow(identifier,payload):
            entered.set();release.wait(3);original(identifier,payload)
        with patch.object(self.store,'write_snapshot',side_effect=slow):
            try:
                self.start();self.assertTrue(entered.wait(1))
                self.m.adapter.od.write(0x6081,9999)
                # Simulated client timeout means no reset/cancel command at all.
                self.assertEqual(self.read(2),1)
            finally:release.set()
            wait_save(self.m)
        data=json.loads(self.store.path(self.m).read_text())
        self.assertEqual(int.from_bytes(bytes.fromhex(data['values']['6081:00']),'little'),1234)
        self.m.adapter.od.write(0x6040,0);self.m.adapter.step(.008)
        self.assertEqual(self.read(2),2)
        before=self.store.path(self.m).read_bytes();self.write(1,0)
        self.assertEqual(self.store.path(self.m).read_bytes(),before)

    def test_failed_save_error_result_stable_reset_and_retry(self):
        before=self.store.path(self.m).read_bytes()
        with patch('functional_model.storage.parameter_store.os.replace',side_effect=OSError(errno.ENOSPC,'disk full')) as write:
            self.start();wait_save(self.m,3)
            self.assertEqual([self.read(s) for s in (1,2,4,5)],[1,3,2004,0])
            for _ in range(3):self.write(1,1);self.m.adapter.step(.008)
            self.assertEqual(write.call_count,1)
            self.assertEqual(self.read(2),3)
            self.assertEqual(self.store.path(self.m).read_bytes(),before)
            self.assertIsNotNone(self.m.save_diagnostic)
            self.assertEqual(self.m.fault_state.phase,'normal')
        self.write(1,0);self.assertEqual(self.read(2),0)
        self.start();wait_save(self.m)
        self.assertIsNone(self.m.save_diagnostic)

    def test_reset_is_a_write_request_even_when_control_already_zero(self):
        for status in (2,3):
            self.m.adapter.od.write_internal(0x2005,0,1)
            self.m.adapter.od.write_internal(0x2005,status,2)
            self.m.adapter.od.write_internal(0x2005,1,4)
            self.write(1,0)
            self.assertEqual(self.read(2),0)
            self.assertEqual(self.read(4),0)

    def test_invalid_selection_and_missing_store_cannot_claim_success(self):
        self.write(3,2);self.write(1,1);self.assertEqual(self.read(2),3)
        self.assertEqual(self.read(4),1007)
        self.write(1,0);self.m.store=None;self.start()
        self.assertEqual(self.read(2),3);self.assertEqual(self.read(4),1)
        self.assertEqual(self.write(1,2)['error']['kind'],'sdo_abort')
        self.assertEqual(self.read(2),3)

    def test_shutdown_waits_for_accepted_save(self):
        entered,release=threading.Event(),threading.Event();original=self.store.write_snapshot
        def slow(identifier,payload):entered.set();release.wait(3);original(identifier,payload)
        with patch.object(self.store,'write_snapshot',side_effect=slow):
            self.start();self.assertTrue(entered.wait(1))
            timer=threading.Timer(.02,release.set);timer.start()
            try:self.m.close()
            finally:release.set();timer.join()
        self.assertEqual(self.m.adapter.od.read(0x2005,2),2)


if __name__=='__main__':unittest.main()
