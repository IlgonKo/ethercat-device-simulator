#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
cd "$ROOT"
# Stopping and inspecting must work even with invalid edits to emulator/.env.
ENV_FILE="$ROOT/emulator/.env.example"
if [[ "${1:-}" == configured ]]; then
    if [[ -f "$ROOT/emulator/.env" ]]; then
        ENV_FILE="$ROOT/emulator/.env"
    fi
else
    unset EMULATOR_HOST EMULATOR_PORT EMULATOR_MODELS EMULATOR_PRESETS EMULATOR_IO_PRESETS EMULATOR_ARTIFACTS
fi
owners="$(docker ps -a --filter label=com.docker.compose.project=dtc-fmu-emulator \
    --format '{{.Label "com.docker.compose.project.working_dir"}}')"
while IFS= read -r owner; do
    if [[ -n "$owner" && "$owner" != "$ROOT" ]]; then
        echo "The dtc-fmu-emulator project belongs to $owner." >&2
        exit 1
    fi
done <<< "$owners"
COMPOSE=(docker compose -p dtc-fmu-emulator --project-directory "$ROOT"
    -f "$ROOT/docker/compose.emulator.yaml" --env-file "$ENV_FILE")
