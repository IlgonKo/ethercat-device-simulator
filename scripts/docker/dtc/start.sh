#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
export DTC_BENCHMARK_TOKEN=''
if [[ $# == 1 && $1 == --benchmark ]]; then
    DTC_BENCHMARK_TOKEN="$(cat /proc/sys/kernel/random/uuid)"
elif (( $# )); then
    echo 'Usage: bash scripts/docker/dtc/start.sh [--benchmark]' >&2
    exit 2
fi
if [[ ! -f dtc/.env ]]; then
    echo 'Create dtc/.env from dtc/.env.example and verify the dedicated NIC.' >&2
    exit 1
fi
# Check before taking over a physical port. Never mount or modify v1 state.
DTC_STATE_PATH="$(PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=src:. python3 - <<'PY'
from pathlib import Path
import sys
from device_profile_runtime.configuration import load
try:
    cfg = load('dtc/.env')
    if cfg.nic != 'eno1':
        raise ValueError('This M3 lab uses only the dedicated eno1 port')
    base=Path('build/rf028').resolve()
    if not cfg.state.is_relative_to(base) or cfg.state==base or cfg.state.is_relative_to(Path('state').resolve()):
        raise ValueError('Use a separate M3 state directory under build/rf028/')
    cfg.state.mkdir(parents=True,exist_ok=True)
    print(cfg.state)
except (OSError, ValueError, KeyError) as exc:
    sys.exit(f'Invalid M3 settings: {exc}')
PY
)"
export DTC_STATE_PATH
export DTC_ENV_PATH="$ROOT/dtc/.env"
"${COMPOSE[@]}" up -d --no-build --force-recreate dtc
