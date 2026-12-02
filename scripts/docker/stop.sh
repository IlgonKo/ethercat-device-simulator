#!/usr/bin/env bash
set -euo pipefail
[[ $# -eq 0 ]] || { echo "Usage: bash scripts/docker/stop.sh"; [[ "${1:-}" == --help ]] && exit 0; exit 2; }
# Stopping an existing service must not depend on a newly edited .env.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
if [[ "$(uname -s)" != Linux ]]; then
    echo "Run these scripts on the Linux Edge PC." >&2
    exit 1
fi
command -v docker >/dev/null || { echo "Docker is not installed." >&2; exit 1; }
container_ids="$(docker ps -aq \
    --filter "label=com.docker.compose.project.working_dir=${PROJECT_ROOT}" \
    --filter "label=com.docker.compose.service=simulator" \
    --filter "label=com.docker.compose.oneoff=False")"
if [[ -z "${container_ids}" ]]; then
    echo "No Simulator container found for this repository; already stopped."
    exit 0
fi
mapfile -t containers <<< "${container_ids}"
if [[ "${#containers[@]}" -ne 1 ]]; then
    echo "Multiple Simulator containers found for this repository; refusing ambiguous stop." >&2
    exit 1
fi
docker stop --timeout 15 "${containers[0]}"
# No --force or --volumes: a failed stop must not trigger removal.
docker rm "${containers[0]}"
echo "Simulator stopped. Parameter files and data volumes are preserved."
