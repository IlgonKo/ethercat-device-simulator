"""M3 supervisor. Keep the ESC alive after loss of the local runtime."""
import argparse
from pathlib import Path
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time

from device_profile_runtime.configuration import parse
from functional_model.configuration import read_env
from functional_model.diagnostics.logging import configure, log


ROOT = Path(__file__).resolve().parents[1]
stopping = False


def stop(signum, frame):
    global stopping
    stopping = True


def supervise(args, folder):
    source = folder/'dtc.env'
    source.write_bytes(args.env_file.read_bytes())
    settings = read_env(source)
    configure('dtc',settings)
    config = parse(settings,source.parent)
    state = folder/'state' if args.validate else args.state_dir
    rpc = folder/'profile.sock'
    # One immutable configuration for both children, even if the original is edited.
    env = dict(os.environ)
    env.update({k:v for k,v in settings.items() if k.startswith('DEVICE_SIMULATOR_')})
    env['DEVICE_SIMULATOR_STATE_DIR'] = str(state)
    binary = ROOT/'bin/cmmt_simulator'
    cmd = [sys.executable, '-m','device_profile_runtime','--env-file',source,
           '--state-dir',state,'--fixture-dir',folder,'--socket',rpc]
    if args.validate:
        cmd.append('--validate')
    slave = channel = None
    profile = subprocess.Popen(cmd,env=env)
    try:
        deadline = time.monotonic()+30
        while not rpc.is_socket():
            if stopping:
                return 0
            if profile.poll() is not None or time.monotonic()>deadline:
                raise RuntimeError('Device Profile Runtime startup failed')
            time.sleep(.01)
        port = config.nic
        stdin = None
        if args.validate:
            port = '--validate'
        elif args.offline:
            port = '--offline'
            channel,stdin = socket.socketpair(socket.AF_UNIX,socket.SOCK_SEQPACKET)
        try:
            slave = subprocess.Popen([binary,port,folder/'cmmt.json',folder/'contract.json',rpc],
                                     env=env,stdin=stdin)
        finally:
            if stdin:
                stdin.close()
        failed = False
        while not stopping:
            if slave.poll() is not None:
                if args.validate and slave.returncode == 0:
                    return profile.wait(timeout=4)
                return slave.returncode or 1
            if not args.validate and not failed and profile.poll() is not None:
                failed = True
                log.emit('SYSTEM','Diagnostic','Runtime exited. Slave retained','ERROR',
                         exit_code=profile.returncode)
            time.sleep(.05)
        return 0
    finally:
        # ESC closes its socket first, then the runtime can flush outstanding saves.
        if slave and slave.poll() is None:
            slave.terminate()
            try:
                slave.wait(timeout=4)
            except subprocess.TimeoutExpired:
                slave.kill()
                slave.wait()
        if channel:
            channel.close()
        try:
            profile.wait(timeout=3)
        except subprocess.TimeoutExpired:
            profile.terminate()
            profile.wait(timeout=2)
        log.emit('SYSTEM','Lifecycle','DTC stopped',profile_exit=profile.returncode,
                 slave_exit=slave.returncode if slave else None)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--env-file',type=Path,default=Path('/config/dtc.env'))
    parser.add_argument('--state-dir',type=Path,default=Path('/state'))
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument('--validate',action='store_true')
    mode.add_argument('--offline',action='store_true')
    args=parser.parse_args()
    signal.signal(signal.SIGINT,stop)
    signal.signal(signal.SIGTERM,stop)
    with tempfile.TemporaryDirectory(prefix='dtc-') as root:
        return supervise(args,Path(root))


if __name__ == '__main__':
    try:
        sys.exit(main())
    except Exception as exc:
        print(f'DTC startup failed: {exc}',file=sys.stderr)
        log.exception('Startup failed')
        sys.exit(1)
