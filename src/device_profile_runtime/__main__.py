"""The Python half of the DTC, serving a single local ESC process."""
import argparse
from pathlib import Path
import sys
import os
from .simulation_time.storage import consume_request

from functional_model.configuration import read_env
from functional_model.diagnostics.logging import configure, log
from functional_model.diagnostics.python_timing import PythonTiming
from functional_model.ipc.server import serve
from .configuration import parse
from .devices import Devices, ProfileStore
from .runtime import Runtime
from .management import listen
from contextlib import nullcontext


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--env-file', required=True, type=Path)
    parser.add_argument('--state-dir', type=Path)
    parser.add_argument('--fixture-dir', required=True, type=Path)
    parser.add_argument('--socket', required=True, type=Path)
    parser.add_argument('--benchmark', action='store_true')
    parser.add_argument('--validate', action='store_true')
    args = parser.parse_args()
    env = read_env(args.env_file)
    configure('device-profile-runtime',env)
    config = parse(env,args.env_file.parent)
    with ProfileStore(args.state_dir or config.state) as store:
        if args.validate:
            fleet = Devices(config, store)
        else:
            manual = args.benchmark or consume_request(store.root, os.getenv('DTC_BENCHMARK_TOKEN'))
            fleet = Runtime(config, store, benchmark=manual)
        try:
            fleet.generate(args.fixture_dir)
            log.emit('SYSTEM','Configuration','Device Profile Runtime',
                     instances=config.interfaces,peer=config.peer,ipc_us=config.ipc_us,
                     devices=[d['id'] for d in config.devices])
            timing = PythonTiming(len(config.devices)) if log.on('DEBUG') else None
            control = nullcontext() if args.validate else listen(fleet, args.socket.with_name('recovery.sock'))
            with control:
                serve(fleet,args.socket,timing)
        finally:
            fleet.close()


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(f'Device Profile Runtime failed: {exc}', file=sys.stderr)
        log.exception('Device Profile Runtime failed')
        sys.exit(1)
