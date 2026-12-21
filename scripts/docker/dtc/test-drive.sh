#!/usr/bin/env bash
# RF-029 stage 4. Test images and disposable data only, no physical interfaces.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../../.."
opts=()
if [[ $# == 1 && $1 == --stall-release && -n ${RF029_MOTION_SERVER_ROOT:-} ]]; then
    opts+=(-e RF029_STALL_RELEASE=1)
elif (( $# != 0 )); then
    echo "Usage: $0 [--stall-release (requires RF029_MOTION_SERVER_ROOT)]" >&2
    exit 2
fi
work="$(mktemp -d)"
emulator=''
tag="rf029-stage4:$(basename "$work")"
cleanup() {
    local rc=$?
    if [[ -n "$emulator" ]]; then
        docker logs --tail 40 "$emulator" || true
        docker rm -f "$emulator" >/dev/null || true
    fi
    docker image rm "$tag-dtc" "$tag-emulator" >/dev/null 2>&1 || true
    rm -f "$work/Probe.fmu"
    rmdir "$work"
    return "$rc"
}
trap cleanup EXIT
common=(--pull never --read-only --cap-drop ALL --security-opt no-new-privileges:true)
ms=()
if [[ -n "${RF029_MOTION_SERVER_ROOT:-}" ]]; then
    test -f "$RF029_MOTION_SERVER_ROOT/motion_server/handlers/command/homing.py"
    for pkg in motion_server device configuration diagnostics ethercat; do
        ms+=(--mount "type=bind,source=$RF029_MOTION_SERVER_ROOT/$pkg,target=/td061/$pkg,readonly")
    done
    ms+=(-e RF029_TD061=1)
fi

docker build --network none -q -f docker/Dtc.Dockerfile --tag "$tag-dtc" .
docker build --network none -q -f docker/Emulator.Dockerfile --tag "$tag-emulator" .
builder="$(sed -n 's/^ARG BUILDER_IMAGE=//p' docker/Dtc.Dockerfile)"
docker run --rm "${common[@]}" --network none --user "$(id -u):$(id -g)" \
    --tmpfs /tmp:exec,mode=1777 -v "$PWD/tests/rf029:/suite:ro" \
    -v "$PWD/model_artifacts/FKrCmmtLinear-v2-linux.fmu:/input.fmu:ro" \
    -v "$work:/out:rw" "$builder" python3 -B /suite/probe.py
emulator="$(docker run -d --init "${common[@]}" --network none \
    --tmpfs /tmp:exec,nosuid,nodev,mode=1777 -v "$PWD/tests/rf029:/suite:ro" \
    -v "$work/Probe.fmu:/probe.fmu:ro" -v "$PWD/model_artifacts:/opt/emulator/model_artifacts:ro" \
    -v "$PWD/emulator/mixed.json:/opt/emulator/emulator/mixed.json:ro" \
    -v "$PWD/emulator/model_presets:/opt/emulator/emulator/model_presets:ro" -v "$PWD/model_presets:/opt/emulator/model_presets:ro" \
    --entrypoint python "$tag-emulator" /suite/host.py)"
docker run --rm --init "${common[@]}" --network "container:$emulator" \
    --tmpfs /tmp:nosuid,nodev,mode=1777 -v "$PWD/tests/rf029:/suite:ro" \
    -v "$PWD/tests/dtc/frame_peer.py:/opt/dtc/frame_peer.py:ro" "${ms[@]}" \
    "${opts[@]}" -e DEVICE_SIMULATOR_SYSTEM_LOGS=0 --entrypoint python3 "$tag-dtc" -S /suite/drive.py
