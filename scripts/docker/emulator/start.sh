#!/usr/bin/env bash
set -euo pipefail
if [[ $# -gt 1 || ( $# == 1 && "$1" != --build ) ]]; then
    echo "Usage: bash scripts/docker/emulator/start.sh [--build]" >&2
    exit 2
fi
source "$(dirname "${BASH_SOURCE[0]}")/common.sh" configured
if [[ "${1:-}" == --build ]]; then
    "${COMPOSE[@]}" build emulator
fi
if ! "${COMPOSE[@]}" up -d --no-build --force-recreate --wait --wait-timeout 40 emulator; then
    "${COMPOSE[@]}" logs --tail 30 emulator >&2 || true
    exit 1
fi
"${COMPOSE[@]}" port --protocol udp emulator 17027
