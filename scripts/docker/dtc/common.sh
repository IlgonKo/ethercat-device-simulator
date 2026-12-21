#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
cd "$ROOT"
unset DTC_STATE_PATH DTC_ENV_PATH
owners="$(docker ps -a --filter label=com.docker.compose.project=dtc-m3 \
    --format '{{.Label "com.docker.compose.project.working_dir"}}')"
while IFS= read -r owner; do
    if [[ -n "$owner" && "$owner" != "$ROOT" ]]; then
        echo "The dtc-m3 project belongs to $owner." >&2
        exit 1
    fi
done <<< "$owners"
# Do not let Compose interpret either multiline .env.
COMPOSE=(docker compose -p dtc-m3 --project-directory "$ROOT"
    -f "$ROOT/docker/compose.dtc.yaml" --env-file /dev/null)
