"""DTC settings. The external host alone selects presets and FMU binaries."""
from dataclasses import dataclass
from pathlib import Path
import re

from functional_model.configuration import name, parse_devices, read_env
from functional_model.diagnostics.logging import settings
from functional_model.remote_io.configuration import REQUIRED, SIGNALS, validate_signal_links
from .communication import CYLINDER, DELAY, DRIVE
from .communication.wire import Layout

IO_TYPES = {'pneumatic_double_acting': CYLINDER, 'analog_delay': DELAY}
PREFIX = 'DEVICE_SIMULATOR_'


@dataclass(frozen=True)
class Configuration:
    devices: tuple
    interfaces: tuple
    state: Path
    nic: str
    ipc_us: int
    peer: tuple
    transport: dict
    timeout_ms: int
    backend: str = "emulator"


def load(path):
    path = Path(path).resolve(strict=True)
    return parse(read_env(path), path.parent)


def parse(env, base):
    def value(key, default=''):
        raw = env.get(PREFIX + key, default).strip()
        if not raw:
            raise ValueError(f'{PREFIX}{key} is required')
        return raw

    def number(key, default='', low=1, high=2147483647):
        raw = value(key, str(default))
        if not raw.isdecimal() or not low <= int(raw) <= high:
            raise ValueError(f'{PREFIX}{key} must be {low}..{high}')
        return int(raw)

    settings(env)
    backend = value('MODEL_BACKEND', 'emulator')
    if backend not in ('emulator', 'omniverse'):
        raise ValueError('DEVICE_SIMULATOR_MODEL_BACKEND must be emulator or omniverse')
    nic = env.get('KICKCAT_INTERFACE', '')
    if nic.startswith('-') or not re.fullmatch(r'[A-Za-z0-9_.:-]{1,15}', nic):
        raise ValueError('Invalid KICKCAT_INTERFACE')
    forbidden = {'FMU_DIR', 'IO_MODELS', 'IO_MODEL_INSTANCES', 'BEHAVIOUR_MODELS',
                 'CONFIG_FILE', 'AXIS_MODELS'}
    for key in forbidden:
        if PREFIX + key in env:
            raise ValueError(f'{PREFIX}{key} is not a DTC setting')
    devices = tuple(sorted(parse_devices(env, external=True),
                           key=lambda d: d['slave_index']))
    ids, axes, interfaces, station_keys = set(), [], {}, set()
    linked = set()
    for index, device in enumerate(devices):
        identifier = device['id']
        name(identifier, 'device name')
        if device['slave_index'] != index or identifier in ids:
            raise ValueError('Expected contiguous bus indices and unique names')
        ids.add(identifier)
        if device['type'] == 'cia402-drive':
            if device['mode'] not in ('linear', 'rotary'):
                raise ValueError('Axis mode must be linear or rotary')
            axes.append((identifier, DRIVE))
            continue
        station_keys.update(PREFIX + f'IO_{identifier}_{k}' for k in ('MODULES', 'BINDINGS'))
        # The two RF-026 I/O interfaces have disjoint signal names. Repeated
        # references across stations must resolve to the same interface.
        for binding in device['bindings']:
            key = binding['instance']
            name(key, 'I/O instance')
            matches = [kind for kind, signals in SIGNALS.items() if binding['signal'] in signals]
            if len(matches) != 1 or interfaces.setdefault(key, matches[0]) != matches[0]:
                raise ValueError(f'Inconsistent I/O interface: {key}')
            linked.add((key, binding['signal']))
    unknown = {k for k in env if k.startswith(PREFIX + 'IO_')} - station_keys
    if unknown:
        raise ValueError(f'Unknown station keys: {sorted(unknown)}')
    validate_signal_links(devices, interfaces)
    # Only M3 requires full inputs at startup. A second station may provide
    # the other half of a cylinder, so check the entire bus together.
    missing = sorted(f'{instance}.{signal}' for instance, kind in interfaces.items()
                     for signal in REQUIRED[kind] if (instance, signal) not in linked)
    if missing:
        raise ValueError('Missing required I/O bindings: ' + ', '.join(missing))
    models = tuple(axes + [(key, IO_TYPES[kind]) for key, kind in interfaces.items()])
    if models:
        for outputs in (False, True):
            Layout(models, outputs)
    return Configuration(
        devices, models, (Path(base) / value('STATE_DIR')).resolve(), nic,
        number('IPC_PERIOD_US', 2000), (value('MODEL_HOST'), number('MODEL_PORT', high=65535)),
        dict(initial_ms=number('MODEL_INITIAL_TIMEOUT_MS', 5000),
             watchdog_ms=number('MODEL_WATCHDOG_MS', 500),
             retry_ms=number('MODEL_RETRY_INTERVAL_MS', 1000)),
        number('MODEL_TIMEOUT_MS', 100, low=10, high=5000), backend)
