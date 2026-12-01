import contextlib
import io
import itertools
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
from functional_model.diagnostics.logging import RuntimeLog, configure, log, settings
from functional_model.diagnostics.fault import AxisFault

P = 'DEVICE_SIMULATOR_'
ROOT = Path(__file__).resolve().parents[2]

class RuntimeLoggingTests(unittest.TestCase):
    def tearDown(self): configure('model', {})

    def test_category_independence_python_and_cpp(self):
        binary = ROOT/'build/timing/test_runtime_logging'
        for values in itertools.product((0,1), repeat=3):
            env = {P+c+'_LOGS':str(v) for c,v in zip(('SYSTEM','DEVICE','DEBUG'),values)}
            env.update({P+'LOG_FORMAT':'json', P+'RUN_ID':'logging-test'})
            logger = RuntimeLog(env)
            out=io.StringIO()
            with contextlib.redirect_stdout(out):
                for c in ('SYSTEM','DEVICE','DEBUG'): logger.emit(c, 'Test', 'hello')
            expected={c for c,v in zip(('SYSTEM','DEVICE','DEBUG'),values) if v}
            rows=[json.loads(x) for x in out.getvalue().splitlines()]
            self.assertEqual({x['category'] for x in rows},expected)
            for x in rows:
                self.assertEqual(x['run_id'],'logging-test');self.assertIn('+00:00',x['timestamp'])
            if binary.exists():
                result=subprocess.run([str(binary)],env={**os.environ,**env},text=True,capture_output=True,check=True)
                rows=[json.loads(x) for x in result.stdout.splitlines()]
                self.assertEqual({x['category'] for x in rows},expected)
                self.assertEqual(result.stderr,'')

    def test_period_validation_and_legacy_precedence(self):
        self.assertTrue(settings({P+'CYCLE_STATS_LOGS':'1'})[0]['DEBUG'])
        self.assertFalse(settings({P+'CYCLE_STATS_LOGS':'1',P+'DEBUG_LOGS':'0'})[0]['DEBUG'])
        for cat in ('DEVICE','DEBUG'):
            for bad in ('0','-1','nan','inf','no'):
                with self.subTest(cat=cat,bad=bad),self.assertRaises(ValueError):
                    settings({P+cat+'_LOGS':'1',P+cat+'_LOG_PERIOD':bad})
                settings({P+cat+'_LOGS':'0',P+cat+'_LOG_PERIOD':bad})
        for cat in ('SYSTEM','DEVICE','DEBUG'):
            with self.assertRaises(ValueError):settings({P+cat+'_LOGS':'maybe'})
        with self.assertRaises(ValueError):settings({P+'LOG_FORMAT':'xml'})

    def test_period_gate_and_disabled_fast_path(self):
        logger=RuntimeLog({P+'DEVICE_LOGS':'1',P+'DEVICE_LOG_PERIOD':'2'})
        self.assertTrue(logger.due('DEVICE','axis0',10))
        self.assertFalse(logger.due('DEVICE','axis0',11.9))
        self.assertTrue(logger.due('DEVICE','axis1',11.9))
        self.assertTrue(logger.due('DEVICE','axis0',12))
        with patch('functional_model.diagnostics.logging.time.monotonic',side_effect=AssertionError):
            self.assertFalse(logger.due('DEBUG','disabled'))

    def test_text_is_one_line_and_error_sink_does_not_raise(self):
        logger=RuntimeLog({});out=io.StringIO()
        with contextlib.redirect_stdout(out):logger.emit('SYSTEM','Test','first\nsecond',detail='x\ny')
        self.assertEqual(len(out.getvalue().splitlines()),1)
        with patch('builtins.print',side_effect=BrokenPipeError):logger.emit('SYSTEM','Test','closed')

    def test_silent_fault_state_and_reset_semantics_survive(self):
        configure('model',{P+'SYSTEM_LOGS':'0'})
        out=io.StringIO();guard=AxisFault(2,bytes(14))
        with contextlib.redirect_stdout(out):
            guard.detect('AXIS_MODEL_EXECUTION_FAILED','injected',restart=True)
            self.assertTrue(guard.response()['restart_required'])
            self.assertTrue(int.from_bytes(bytes.fromhex(guard.response()['data'])[:2],'little')&8)
            self.assertEqual(guard.prepare(b'\x80\x00'+bytes(22)),(None,False))
            guard.fault.acknowledge();guard.fault.resolve()
        self.assertEqual(out.getvalue(),'')
        self.assertIsNotNone(guard.fault.value['history']['resolved_at'])

    def test_axis_snapshot_is_read_only_and_rate_limited(self):
        from functional_model.runtime.axis import Model
        m=Model();self.addCleanup(m.close)
        configure('model',{P+'SYSTEM_LOGS':'0',P+'DEVICE_LOGS':'1',P+'LOG_FORMAT':'json'})
        out=io.StringIO()
        with patch.object(m.adapter,'step',side_effect=AssertionError('logging stepped FMU')),contextlib.redirect_stdout(out):
            a=m.exchange(dict(active=False,reads=[dict(index=0x6041,subindex=0)]))
            b=m.exchange(dict(active=False,reads=[dict(index=0x6041,subindex=0)]))
        self.assertEqual(a['values'],b['values'])
        rows=[json.loads(x) for x in out.getvalue().splitlines()]
        self.assertEqual(len(rows),1);self.assertEqual(rows[0]['kind'],'Axis')
        self.assertEqual(rows[0]['actual_position'],m.adapter.od.read(0x6064))

    def test_io_snapshot_does_not_compute_or_change_values(self):
        from tests.unit.test_remote_io import RemoteIOTests
        fixture=RemoteIOTests();self.addCleanup(fixture.doCleanups)
        runtime,model=fixture.runtime()
        configure('model',{P+'SYSTEM_LOGS':'0',P+'DEVICE_LOGS':'1',P+'LOG_FORMAT':'json'})
        out=io.StringIO()
        with contextlib.redirect_stdout(out):
            a=fixture.snapshot(runtime);b=fixture.snapshot(runtime,seq=2)
        self.assertEqual(a['stations'],b['stations']);self.assertEqual(model.calls,[])
        rows=[json.loads(x) for x in out.getvalue().splitlines()]
        self.assertEqual(len(rows),2);self.assertTrue(all(x['kind']=='IO' for x in rows))

    def test_parameter_storage_independent_of_logging(self):
        from functional_model.runtime.axis import Model
        from functional_model.storage.parameter_store import ParameterStore
        m=Model();self.addCleanup(m.close)
        configure('model',{P+'SYSTEM_LOGS':'0'})
        with tempfile.TemporaryDirectory() as folder, ParameterStore(folder) as store:
            out=io.StringIO()
            with contextlib.redirect_stdout(out):store.save(m)
            raw=store.path(m).read_bytes()
            m.adapter.od.write(0x6081,123)
            with contextlib.redirect_stdout(out):self.assertTrue(store.load(m))
            self.assertEqual(raw,store.path(m).read_bytes());self.assertEqual(out.getvalue(),'')

    def test_io_debug_timing_preserves_step_and_has_model_identity(self):
        from tests.unit.test_remote_io import RemoteIOTests
        fixture=RemoteIOTests();self.addCleanup(fixture.doCleanups)
        configure('model',{P+'SYSTEM_LOGS':'0',P+'DEBUG_LOGS':'1',P+'LOG_FORMAT':'json'})
        runtime,model=fixture.runtime();fixture.snapshot(runtime)
        out=io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertTrue(runtime.step_once('c'))
            runtime.instances['c']['timing'].flush('test')
        self.assertEqual(len(model.calls),1)
        record=json.loads(out.getvalue());self.assertEqual(record['category'],'DEBUG')
        self.assertEqual(record['model_id'],'c')
        self.assertEqual(record['metrics']['io_step_and_publish']['count'],1)
