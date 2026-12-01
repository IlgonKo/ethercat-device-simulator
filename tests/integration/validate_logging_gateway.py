"""NIC-free SDO wire/Abort regression with Device logging on and off.
Run from the Docker builder: python3 tests/integration/validate_logging_gateway.py
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT=Path(__file__).resolve().parents[2]
def main():
    summaries=[]
    for enabled in ('0','1'):
        with tempfile.TemporaryDirectory(prefix='rf023-gateway-') as folder:
            root=Path(folder);sock=root/'model.sock';fixture=root/'fixture'
            env=dict(os.environ,KICKCAT_INTERFACE='unused',DEVICE_SIMULATOR_SYSTEM_LOGS='0',DEVICE_SIMULATOR_DEVICE_LOGS=enabled,
                     DEVICE_SIMULATOR_DEBUG_LOGS='0',DEVICE_SIMULATOR_LOG_FORMAT='json',
                     DEVICE_SIMULATOR_STATE_DIR=str(root/'state'),DEVICE_SIMULATOR_BUS='0:axis:cia402-drive',
                     DEVICE_SIMULATOR_AXIS_NAMES='0:logging-axis',DEVICE_SIMULATOR_AXIS_MODELS='0:copley_drive_sim',
                     DEVICE_SIMULATOR_AXIS_MODES='0:linear',DEVICE_SIMULATOR_FMU_DIR=str(ROOT/'model_artifacts'))
            with (root/'model.log').open('w+') as out:
                host=subprocess.Popen([sys.executable,'-m','functional_model','--environment',
                                       '--fixture-dir',str(fixture),'--socket',str(sock)],env=env,stdout=out,stderr=out)
                try:
                    for _ in range(200):
                        if sock.exists():break
                        if host.poll() is not None:raise RuntimeError((root/'model.log').read_text())
                        time.sleep(.02)
                    else:raise TimeoutError('model startup')
                    result=subprocess.run([str(ROOT/'build/timing/test_sdo_gateway'),str(fixture/'cmmt.json'),
                                           str(fixture/'contract.json'),str(sock)],env=env,capture_output=True,text=True,timeout=30)
                    assert result.returncode==0,result.stdout+result.stderr
                    rows=[json.loads(x) for x in result.stdout.splitlines() if x.startswith('{')]
                    if enabled=='0':assert rows==[],rows
                    else:
                        assert all(x['category']=='DEVICE' and x['kind']=='SDO' for x in rows)
                        codes={x['abort_code'] for x in rows if x['message']=='SDO Abort'}
                        assert {'0x06010002','0x06020000','0x06090011','0x06070010'}<=codes,codes
                        assert any(x['message']=='SDO response' for x in rows)
                    summaries.append(dict(device_logs=int(enabled),wire_regression='passed',log_records=len(rows)))
                    host.wait(timeout=5);assert host.returncode==0,(root/'model.log').read_text()
                finally:
                    if host.poll() is None:host.terminate();host.wait(timeout=5)
    print(json.dumps(summaries))
if __name__=='__main__':main()
