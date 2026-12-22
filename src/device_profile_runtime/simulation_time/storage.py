"""The last qualified benchmark per execution backend. No saved operating ratio."""
from dataclasses import asdict
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from .benchmark import Measurement
from .clock import STEP_NS


class BenchmarkStore:
    def __init__(self, root, config):
        self.path = Path(root) / 'simulation_time' / (config.backend + '.json')
        # Compare parsed hardware and bindings only. IPs, logging, session
        # numbers and formatting in the environment do not identify a model.
        self.setup = json.loads(json.dumps(dict(
            schema=1, backend=config.backend, step_ns=STEP_NS,
            devices=config.devices, interfaces=config.interfaces)))

    def load(self):
        try:
            record = json.loads(self.path.read_text())
            if not isinstance(record, dict) or record['configuration'] != self.setup:
                return None
            result = Measurement(**record['measurement'])
            if result.available == record['available']:
                return result
        except (FileNotFoundError, KeyError, ValueError, TypeError):
            pass
        return None

    def save(self, result):
        data = dict(configuration=self.setup, measurement=asdict(result),
                    available=result.available)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with NamedTemporaryFile('w', dir=self.path.parent, delete=False) as f:
            tmp = Path(f.name)
            try:
                json.dump(data, f, sort_keys=True, indent=2)
                f.flush()
                os.fsync(f.fileno())
                os.replace(tmp, self.path)
            finally:
                tmp.unlink(missing_ok=True)


def consume_request(root, token):
    """A Compose recreate gets a fresh token. A restart keeps the old one."""
    if not token:
        return False
    path = Path(root) / 'simulation_time' / 'manual-request'
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists() and path.read_text() == token:
        return False
    path.write_text(token)
    return True
