"""TD-007 CoE mailbox -> Slave gateway -> IPC -> native FMU save lifecycle.

Storage latency/failure injection is confined to this test process. Production
code has no fault-injection switches. No NIC or running session is used.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
ROOT = Path(__file__).resolve().parents[2]
WORKER = r"""
import errno, sys, threading, time
from pathlib import Path
from functional_model.storage.parameter_store import ParameterStore
from functional_model.runtime.service import main
gate=Path(sys.argv.pop(1)); original=ParameterStore.write_snapshot; calls=0
def controlled(self, identifier, payload):
    global calls
    if threading.current_thread() is not threading.main_thread():
        calls+=1
        (gate/'count').write_text(str(calls))
        if calls==1:
            (gate/'started').touch()
            deadline=time.monotonic()+15
            while not (gate/'release').exists():
                if time.monotonic()>deadline:raise TimeoutError('Test gate timeout')
                time.sleep(.001)
        if calls==2:raise OSError(errno.ENOSPC,'Injected storage full')
    return original(self,identifier,payload)
ParameterStore.write_snapshot=controlled
main()
"""
for model in ('f_kr_cmmt','copley_drive_sim'):
    with tempfile.TemporaryDirectory(prefix='td007-wire-') as tmp:
        root=Path(tmp); envfile=root/'test.env'; sock=root/'model.sock'; fixture=root/'fixture'
        envfile.write_text(f"""KICKCAT_INTERFACE=unused
DEVICE_SIMULATOR_STATE_DIR={root/'state'}
DEVICE_SIMULATOR_BUS=0:axis:cia402-drive
DEVICE_SIMULATOR_AXIS_NAMES=0:test-axis
DEVICE_SIMULATOR_AXIS_MODELS=0:{model}
DEVICE_SIMULATOR_AXIS_MODES=0:linear
DEVICE_SIMULATOR_FMU_DIR={ROOT/'model_artifacts'}
""")
        env=dict(os.environ,PYTHONPATH=str(ROOT/'src')+':'+str(ROOT))
        with (root/'model.log').open('w+') as log:
            process=subprocess.Popen([sys.executable,'-c',WORKER,str(root),
                '--env-file',str(envfile),'--fixture-dir',str(fixture),'--socket',str(sock)],
                cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
            try:
                for _ in range(200):
                    if sock.exists():break
                    if process.poll() is not None:raise RuntimeError('Model exited before ready')
                    time.sleep(.05)
                else:raise TimeoutError('Model not ready')
                subprocess.run([str(ROOT/'build/timing/test_sdo_gateway'),str(fixture/'cmmt.json'),
                    str(fixture/'contract.json'),str(sock),'save',str(root)],
                    check=True,timeout=30,cwd=ROOT,env=env)
                if process.wait(timeout=5)!=0:raise RuntimeError('Model exited with an error')
            except Exception:
                log.flush();log.seek(0);print(log.read(),file=sys.stderr);raise
            finally:
                if process.poll() is None:
                    process.terminate()
                    try:process.wait(timeout=5)
                    except subprocess.TimeoutExpired:process.kill();process.wait(timeout=5)
