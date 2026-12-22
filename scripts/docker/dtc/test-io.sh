#!/usr/bin/env bash
# RF-030 stage 4. Private loopback only, no NIC or state directory mounts.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../../.."
work="$(mktemp -d)"
emulator=''
tag="rf030-stage4:$(basename "$work")"
cleanup() {
    local rc=$?
    if [[ -n "$emulator" ]]; then
        docker logs --tail 40 "$emulator" || true
        docker rm -f "$emulator" >/dev/null || true
    fi
    docker image rm "$tag-dtc" "$tag-emulator" >/dev/null 2>&1 || true
    rm -f "$work/invalid.env" "$work/invalid.log"
    rmdir "$work"
    return "$rc"
}
trap cleanup EXIT
common=(--pull never --read-only --cap-drop ALL --security-opt no-new-privileges:true)
docker build --network none -q -f docker/Dtc.Dockerfile --tag "$tag-dtc" .
docker build --network none -q -f docker/Emulator.Dockerfile --tag "$tag-emulator" .

sed 's/2:DO:0=cylinder0.retract,//' dtc/remote-io.env.example >"$work/invalid.env"
if docker run --rm "${common[@]}" --network none --tmpfs /tmp:mode=1777 \
    -v "$work/invalid.env:/config/dtc.env:ro" "$tag-dtc" --validate >"$work/invalid.log" 2>&1; then
    echo "DTC accepted an incomplete cylinder" >&2
    exit 1
fi
grep -Fq 'Missing required I/O bindings: cylinder0.retract' "$work/invalid.log" || {
    cat "$work/invalid.log" >&2
    exit 1
}

echo 'Incomplete bindings rejected as expected (cylinder0.retract)'
emulator="$(docker run -d --init "${common[@]}" --network none \
    --tmpfs /tmp:exec,nosuid,nodev,mode=1777 \
    -v "$PWD/model_artifacts:/opt/emulator/model_artifacts:ro" \
    -v "$PWD/emulator/remote-io.json:/opt/emulator/emulator/models.json:ro" \
    -v "$PWD/emulator/model_presets:/opt/emulator/emulator/model_presets:ro" \
    -v "$PWD/model_presets:/opt/emulator/model_presets:ro" "$tag-emulator")"
docker run --rm --init "${common[@]}" --network "container:$emulator" \
    --tmpfs /tmp:nosuid,nodev,mode=1777 \
    -v "$PWD/tests/dtc:/opt/dtc/tests/dtc:ro" \
    -v "$PWD/tests/rf030:/suite:ro" \
    -v "$PWD/dtc/remote-io.env.example:/opt/dtc/dtc/remote-io.env.example:ro" \
    -e DTC_TEST_BINARY=/opt/dtc/bin/cmmt_simulator -e DEVICE_SIMULATOR_SYSTEM_LOGS=0 \
    --entrypoint python3 "$tag-dtc" -S /suite/io_exchange.py
