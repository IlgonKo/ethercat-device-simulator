#!/usr/bin/env bash
# Isolated RF-032 lab. No NIC, production volume or host network access.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../../.."
work="$(mktemp -d)"
chmod 755 "$work"
tag="rf032-stage4:$(basename "$work")"
emulator=''
cleanup() {
    local rc=$?
    if [[ -n "$emulator" ]]; then
        docker logs --tail 40 "$emulator" || true
        docker rm -f "$emulator" >/dev/null || true
    fi
    docker image rm "$tag-dtc" "$tag-emulator" >/dev/null 2>&1 || true
    rm -f "$work/hold" "$work/exit" "$work/fail" "$work/init-error"
    rmdir "$work"
    return "$rc"
}
trap cleanup EXIT
common=(--pull never --read-only --cap-drop ALL --security-opt no-new-privileges:true)
docker build --network none -q -f docker/Dtc.Dockerfile --tag "$tag-dtc" .
docker build --network none -q -f docker/Emulator.Dockerfile --tag "$tag-emulator" .
emulator="$(docker run -d --init "${common[@]}" --network none \
    --tmpfs /tmp:exec,nosuid,nodev,mode=1777 \
    -v "$PWD/model_artifacts:/opt/emulator/model_artifacts:ro" \
    -v "$PWD/emulator/time-gear.json:/opt/emulator/emulator/models.json:ro" \
    -v "$PWD/emulator/model_presets:/opt/emulator/emulator/model_presets:ro" \
    -v "$PWD/model_presets:/opt/emulator/model_presets:ro" \
    -v "$work:/control:ro" -v "$PWD/tests/rf032:/suite:ro" \
    --entrypoint python "$tag-emulator" /suite/host.py)"
docker run --rm --init "${common[@]}" --network "container:$emulator" \
    --user "$(id -u):$(id -g)" --tmpfs /tmp:nosuid,nodev,mode=1777 \
    -v "$PWD/tests:/opt/dtc/tests:ro" -v "$PWD/tests/rf032:/suite:ro" \
    -v "$work:/control" -v "$PWD/dtc/time-gear.env.example:/config/dtc.env:ro" \
    -e DTC_TEST_BINARY=/opt/dtc/bin/cmmt_simulator -e DEVICE_SIMULATOR_SYSTEM_LOGS=1 \
    --entrypoint python3 "$tag-dtc" -S /suite/recovery.py
