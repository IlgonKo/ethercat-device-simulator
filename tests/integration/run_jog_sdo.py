"""TD-006 real CoE mailbox + Slave gateway + IPC + FMU, without a NIC."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
ROOT=Path(__file__).resolve().parents[2]
for mode in ('linear','rotary'):
    with tempfile.TemporaryDirectory(prefix='td006-wire-') as tmp:
        root=Path(tmp);envfile=root/'test.env';sock=root/'model.sock';fixture=root/'fixture'
        envfile.write_text(f"""KICKCAT_INTERFACE=unused
DEVICE_SIMULATOR_STATE_DIR={root/'state'}
DEVICE_SIMULATOR_BUS=0:axis:cia402-drive
DEVICE_SIMULATOR_AXIS_NAMES=0:test-axis
DEVICE_SIMULATOR_AXIS_MODELS=0:f_kr_cmmt
DEVICE_SIMULATOR_AXIS_MODES=0:{mode}
DEVICE_SIMULATOR_FMU_DIR={ROOT/'model_artifacts'}
""")
        env=dict(os.environ,PYTHONPATH=str(ROOT/'src')+':'+str(ROOT))
        with (root/'model.log').open('w+') as log:
            process=subprocess.Popen([sys.executable,'-m','functional_model','--env-file',str(envfile),
                '--fixture-dir',str(fixture),'--socket',str(sock)],cwd=ROOT,env=env,stdout=log,stderr=subprocess.STDOUT)
            try:
                for _ in range(200):
                    if sock.exists():break
                    if process.poll() is not None:raise RuntimeError('Model exited before ready')
                    time.sleep(.05)
                else:raise TimeoutError('Model not ready')
                subprocess.run([str(ROOT/'build/timing/test_sdo_gateway'),str(fixture/'cmmt.json'),
                    str(fixture/'contract.json'),str(sock),'jog'],check=True,timeout=30,cwd=ROOT,env=env)
                if process.wait(timeout=5)!=0:raise RuntimeError('Model exited with an error')
            except Exception:
                log.flush();log.seek(0);print(log.read(),file=sys.stderr);raise
            finally:
                if process.poll() is None:
                    process.terminate()
                    try:process.wait(timeout=5)
                    except subprocess.TimeoutExpired:process.kill();process.wait(timeout=5)
