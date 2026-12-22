#!/usr/bin/env bash
# Isolated RF-031 lab. No NIC, production volume or host network access.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../../.."
work="$(mktemp -d)"
chmod 755 "$work"
tag="rf031-stage4:$(basename "$work")"
emulator=''
cleanup() {
    local rc=$?
    if [[ -n "$emulator" ]]; then
        docker logs --tail 40 "$emulator" || true
        docker rm -f "$emulator" >/dev/null || true
    fi
    docker image rm "$tag-dtc" "$tag-emulator" >/dev/null 2>&1 || true
    rm -f "$work/hold"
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
    -v "$work:/control:ro" -v "$PWD/tests/rf031:/suite:ro" \
    --entrypoint python "$tag-emulator" /suite/host.py)"
docker run --rm --init "${common[@]}" --network "container:$emulator" \
    --user "$(id -u):$(id -g)" --tmpfs /tmp:nosuid,nodev,mode=1777 \
    -v "$PWD/tests/dtc:/opt/dtc/tests/dtc:ro" -v "$PWD/tests/rf031:/suite:ro" \
    -v "$work:/control" -v "$PWD/dtc/time-gear.env.example:/config/dtc.env:ro" \
    -e DTC_TEST_BINARY=/opt/dtc/bin/cmmt_simulator -e DEVICE_SIMULATOR_SYSTEM_LOGS=1 \
    --entrypoint python3 "$tag-dtc" -S /suite/time_gear.py
logs="$(docker logs "$emulator" 2>&1)"
[[ "$(grep -c 'Measured 1000 steps' <<< "$logs")" == 2 ]]
for name in analog0 analog1; do
    [[ "$(grep -c "$name .*matched at step 8" <<< "$logs")" -ge 3 ]]
done
