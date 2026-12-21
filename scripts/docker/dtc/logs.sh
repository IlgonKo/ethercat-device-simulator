#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
"${COMPOSE[@]}" logs --tail 120 -f dtc
