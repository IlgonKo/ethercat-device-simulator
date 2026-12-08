"""Exercise shell dispatch/failure behavior with a fake Docker CLI, never a NIC."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


@unittest.skipUnless(sys.platform.startswith('linux'), 'Linux bash entrypoints')
class DockerScriptTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / 'project with spaces'
        shutil.copytree(Path(__file__).resolve().parents[2] / 'scripts/docker', self.root / 'scripts/docker')
        # Shell-dispatch tests use a prepared-input stub; checksums have separate tests.
        (self.root / 'scripts/docker/prepare-inputs.py').write_text('raise SystemExit(0)\n')
        repository = Path(__file__).resolve().parents[2]
        (self.root / 'src/functional_model').mkdir(parents=True)
        shutil.copy2(repository / 'src/functional_model/configuration.py', self.root / 'src/functional_model/configuration.py')
        shutil.copytree(repository / 'src/functional_model/diagnostics', self.root / 'src/functional_model/diagnostics')
        shutil.copy2(repository / '.env.example', self.root / '.env')
        self.bin = Path(self.temp.name) / 'bin'
        self.bin.mkdir()
        self.log = Path(self.temp.name) / 'calls.jsonl'
        fake = self.bin / 'docker'
        fake.write_text('''#!/usr/bin/env python3
import json,os,sys
with open(os.environ['CALL_LOG'],'a') as f:f.write(json.dumps(sys.argv[1:])+'\\n')
args=sys.argv[1:]
if 'ps' in args:
    if 'FAKE_CONTAINER_IDS' in os.environ: print(os.environ['FAKE_CONTAINER_IDS'])
    elif os.environ.get('FAKE_BUSY'): print('running-container')
if os.environ.get('FAKE_FAIL') in args: sys.exit(9)
''')
        fake.chmod(0o755)
        self.env = {**os.environ, 'PATH': str(self.bin)+os.pathsep+os.environ['PATH'], 'CALL_LOG': str(self.log)}

    def run_script(self, name, *args, **env):
        result = subprocess.run(['bash', str(self.root / 'scripts/docker' / name), *args],
                                cwd=self.temp.name, env={**self.env, **env}, capture_output=True, text=True)
        calls = [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []
        return result, calls

    def test_start_build_from_other_directory(self):
        result, calls = self.run_script('start.sh', '--build')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(len(calls), 3)
        self.assertIn('build', calls[1])
        self.assertIn('--force-recreate', calls[2])
        self.assertIn('--wait', calls[2])
        for call in calls:
            self.assertIn(str(self.root / 'build/compose.env'), call)
            self.assertIn(str(self.root / 'docker/compose.yaml'), call)
            self.assertEqual(call[call.index('--project-directory') + 1], str(self.root))

    def test_failed_build_does_not_start_or_stop(self):
        result, calls = self.run_script('start.sh', '--build', FAKE_FAIL='build')
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(any('up' in call or 'stop' in call for call in calls))

    def test_multiline_env_is_normalized_without_modifying_source(self):
        path = self.root / '.env'
        original = path.read_text().replace('0: virtual-axis-0, ', '0: virtual-axis-0,\\\n    ')
        path.write_text(original)
        result, calls = self.run_script('status.sh')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(path.read_text(), original)
        normalized = (self.root / 'build/compose.env').read_text()
        self.assertIn('DEVICE_SIMULATOR_AXIS_NAMES="0: virtual-axis-0,', normalized)
        self.assertEqual(len([x for x in normalized.splitlines() if 'DEVICE_SIMULATOR_AXIS_NAMES=' in x]), 1)

    def test_io_models_normalize_without_pythonpath_from_other_directory(self):
        repository = Path(__file__).resolve().parents[2]
        shutil.copytree(repository / 'src/functional_model/remote_io', self.root / 'src/functional_model/remote_io')
        shutil.copytree(repository / 'device_descriptions', self.root / 'device_descriptions')
        shutil.copytree(repository / 'model_presets', self.root / 'model_presets')
        shutil.copy2(repository / 'tests/fixtures/cpx-fmu.env', self.root / '.env')
        original = (self.root / '.env').read_bytes()
        result, calls = self.run_script('status.sh', PYTHONPATH='')
        self.assertEqual(result.returncode, 0, result.stderr)
        normalized = (self.root / 'build/compose.env').read_text()
        self.assertIn('DEVICE_SIMULATOR_IO_MODELS=', normalized)
        self.assertIn('DEVICE_SIMULATOR_IO_MODEL_INSTANCES=', normalized)
        self.assertEqual((self.root / '.env').read_bytes(), original)

    def test_stop_removes_only_service_without_volumes(self):
        result, calls = self.run_script('stop.sh', FAKE_CONTAINER_IDS='existing-id')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls, [
            ['ps', '-aq', '--filter', 'label=com.docker.compose.project.working_dir='+str(self.root),
             '--filter', 'label=com.docker.compose.service=simulator',
             '--filter', 'label=com.docker.compose.oneoff=False'],
            ['stop', '--timeout', '15', 'existing-id'], ['rm', 'existing-id']])

    def test_stop_ignores_invalid_missing_or_renamed_environment(self):
        path = self.root / '.env'
        # Even importing configuration or normalization would fail this test.
        (self.root / 'scripts/docker/prepare-env.py').write_text('raise RuntimeError("must not run")')
        for content in ('invalid config', None, 'DEVICE_SIMULATOR_CONTAINER_NAME=changed-name'):
            with self.subTest(content=content):
                if path.exists(): path.unlink()
                if content is not None: path.write_text(content)
                if self.log.exists(): self.log.unlink()
                result, calls = self.run_script('stop.sh', FAKE_CONTAINER_IDS='original-id')
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertEqual(calls[-1], ['rm', 'original-id'])
                self.assertEqual(path.read_text() if path.exists() else None, content)

    def test_stop_with_no_target_is_idempotent(self):
        result, calls = self.run_script('stop.sh', FAKE_CONTAINER_IDS='')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('already stopped', result.stdout)
        self.assertEqual(len(calls), 1)

    def test_stop_refuses_multiple_targets(self):
        result, calls = self.run_script('stop.sh', FAKE_CONTAINER_IDS='first'+chr(10)+'second')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Multiple', result.stderr)
        self.assertEqual(len(calls), 1)

    def test_stop_propagates_docker_failures_without_forced_cleanup(self):
        for failed, count in [('ps',1), ('stop',2), ('rm',3)]:
            with self.subTest(failed=failed):
                if self.log.exists(): self.log.unlink()
                result, calls = self.run_script('stop.sh', FAKE_CONTAINER_IDS='original-id', FAKE_FAIL=failed)
                self.assertEqual(result.returncode, 9)
                self.assertEqual(len(calls), count)
                self.assertNotIn('Simulator stopped.', result.stdout)
                self.assertTrue(all('--volumes' not in c and '-f' not in c for c in calls))

    def test_start_still_rejects_invalid_configuration(self):
        (self.root / '.env').write_text('KICKCAT_INTERFACE=enp1s0'+chr(10)+'DEVICE_SIMULATOR_BUS=invalid')
        result, calls = self.run_script('start.sh')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(calls, [])

    def test_stop_rejects_invalid_arguments_before_query(self):
        result, calls = self.run_script('stop.sh', '--unknown')
        self.assertEqual(result.returncode, 2)
        self.assertEqual(calls, [])

    def test_validate_refuses_live_service(self):
        result, calls = self.run_script('validate.sh', FAKE_BUSY='1')
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(any('run' in call for call in calls))

    def test_invalid_arguments_and_missing_env_do_not_call_docker(self):
        result, calls = self.run_script('start.sh', '--unknown')
        self.assertEqual(result.returncode, 2)
        self.assertEqual(calls, [])
        (self.root / '.env').unlink()
        result, calls = self.run_script('start.sh')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(calls, [])

    def test_external_fmu_override_only_when_explicit(self):
        result, calls = self.run_script('status.sh')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(any('compose.external-fmu.yaml' in str(c) for c in calls))
        with (self.root / '.env').open('a') as f:
            f.write('\nDEVICE_SIMULATOR_FMU_DIR=./custom-fmu\n')
        self.log.unlink()
        result, calls = self.run_script('status.sh')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(all(str(self.root / 'docker/compose.external-fmu.yaml') in c for c in calls))


if __name__ == '__main__':
    unittest.main()
