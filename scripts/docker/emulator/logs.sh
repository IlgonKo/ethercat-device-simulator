#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/common.sh" defaults
"${COMPOSE[@]}" logs --tail 100 "$@" emulator
