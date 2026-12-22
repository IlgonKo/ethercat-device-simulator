#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
docker exec dtc-m3 python3 -S -m device_profile_runtime.management "$@"
