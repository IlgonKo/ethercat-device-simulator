#!/usr/bin/env bash
set -euo pipefail
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
config="$ROOT/dtc/.env"
if [[ ! -f "$config" ]]; then config="$ROOT/dtc/.env.example"; fi
docker run --rm --pull never --network none --read-only --cap-drop ALL \
    --security-opt no-new-privileges:true --tmpfs /tmp:mode=1777,nosuid,nodev \
    --mount "type=bind,source=$config,target=/config/dtc.env,readonly" \
    dtc-device-profile-runtime:m3 --validate
