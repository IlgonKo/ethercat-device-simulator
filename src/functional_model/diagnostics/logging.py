"""RF-023 console presentation. Diagnostic state is owned by its existing callers."""
from datetime import datetime, timezone
import json
import math
import os
import sys
import threading
import time
import traceback

PREFIX = 'DEVICE_SIMULATOR_'

def settings(env):
    def flag(key, default):
        value = str(env.get(PREFIX + key, default)).lower()
        if value not in ('0', '1', 'false', 'true'):
            raise ValueError(PREFIX + key + ' must be true/false or 1/0')
        return value in ('1', 'true')
    # Validate the legacy flag as well, but explicit DEBUG_LOGS wins.
    legacy = flag('CYCLE_STATS_LOGS', '0')
    enabled = dict(SYSTEM=flag('SYSTEM_LOGS', '1'), DEVICE=flag('DEVICE_LOGS', '0'),
                   DEBUG=flag('DEBUG_LOGS', '1' if legacy else '0'))
    periods = {}
    for category in ('DEVICE', 'DEBUG'):
        value = env.get(PREFIX + category + '_LOG_PERIOD', '1.0')
        if enabled[category]:
            try: seconds = float(value)
            except (TypeError, ValueError): raise ValueError(category + ' log period must be a finite positive number') from None
            if not math.isfinite(seconds) or seconds <= 0:
                raise ValueError(category + ' log period must be a finite positive number')
            periods[category] = seconds
        else: periods[category] = 1.0
    fmt = env.get(PREFIX + 'LOG_FORMAT', 'text').lower()
    if fmt not in ('text', 'json'): raise ValueError(PREFIX + 'LOG_FORMAT must be text or json')
    return enabled, periods, fmt

class RuntimeLog:
    def __init__(self, env=None, component='model'):
        env = os.environ if env is None else env
        self.enabled, self.periods, self.format = settings(env)
        self.component = component
        self.run_id = env.get(PREFIX + 'RUN_ID', '') or 'standalone'
        self.last = {}
        self.lock = threading.RLock()

    def on(self, category): return self.enabled[category]

    def due(self, category, key, now=None):
        if not self.on(category): return False
        now = time.monotonic() if now is None else now
        with self.lock:
            if key in self.last and now - self.last[key] < self.periods[category]: return False
            self.last[key] = now
        return True

    def emit(self, category, kind, message, level='INFO', **fields):
        if not self.on(category): return
        try:
            record = dict(timestamp=datetime.now(timezone.utc).isoformat(timespec='milliseconds'),
                          level=level, category=category, kind=kind, component=self.component,
                          run_id=self.run_id, message=message, **fields)
            if self.format == 'json': line = json.dumps(record, ensure_ascii=False, separators=(',', ':'), default=str)
            else:
                detail = ' '.join(k + '=' + json.dumps(v, ensure_ascii=False, separators=(',', ':'), default=str)
                                  for k,v in fields.items())
                line = (f"{record['timestamp']} {level:<5} {category} [{kind}] {self.component} "
                        f"run={self.run_id} | {message}" + (' | ' + detail if detail else ''))
                line = line.replace('\r', '\\r').replace('\n', '\\n')
            with self.lock: print(line, flush=True)
        except (OSError, ValueError):
            # A closed/broken log destination must not change device behavior.
            pass

    def diagnostic(self, value, action='detected'):
        definition = value['definition']
        level = 'INFO' if action in ('resolved', 'acknowledged') else ('WARN' if definition['level']=='alarm' else 'ERROR')
        self.emit('SYSTEM', 'Diagnostic', value['detail'], level, action=action,
                  code=definition['code'], source=value['source'], diagnostic_id=value['diagnostic_id'],
                  context=value.get('context', {}))
        self.emit('DEBUG', 'Diagnostic', 'Diagnostic detail', 'DEBUG', diagnostic=value, action=action)

    def exception(self, message):
        if self.on('DEBUG'): self.emit('DEBUG', 'Exception', message, 'ERROR', traceback=traceback.format_exc())

log = RuntimeLog()

def configure(component, env=None):
    # Keep the shared object stable for modules that imported it before startup.
    fresh = RuntimeLog(env, component)
    log.__dict__.update(fresh.__dict__)
    return log
