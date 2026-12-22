#!/usr/bin/env bash
set -euo pipefail
# DTC and Emulator share a private loopback namespace, no host NIC or port.
source "$(dirname "${BASH_SOURCE[0]}")/common.sh"
work="$(mktemp -d)"
dtc=''
emulator=''
cleanup_dtc_test() {
    local result=$?
    if (( result != 0 )); then
        for id in "$dtc" "$emulator"; do
            if [[ -n "$id" ]]; then docker logs --tail 14 "$id" >&2 || true; fi
        done
    fi
    if [[ -n "$emulator" ]]; then docker rm -f "$emulator" >/dev/null || true; fi
    if [[ -n "$dtc" ]]; then docker rm -f "$dtc" >/dev/null || true; fi
    rm -f "$work/test.env"
    rmdir "$work"
}
trap cleanup_dtc_test EXIT
sed 's/^DEVICE_SIMULATOR_DEBUG_LOGS=.*/DEVICE_SIMULATOR_DEBUG_LOGS=1/;s/^DEVICE_SIMULATOR_DEBUG_LOG_PERIOD=.*/DEVICE_SIMULATOR_DEBUG_LOG_PERIOD=0.25/' \
    dtc/.env.example > "$work/test.env"
common=(--init --pull never --read-only --cap-drop ALL --security-opt no-new-privileges:true)
dtc="$(docker run -d "${common[@]}" --network none --tmpfs /tmp:mode=1777,nosuid,nodev \
    --tmpfs /state:mode=0700,nosuid,nodev \
    --mount "type=bind,source=$work/test.env,target=/config/dtc.env,readonly" \
    "${DTC_TEST_IMAGE:-dtc-device-profile-runtime:m3}" --offline)"
wait_dtc_log() {
    local pattern="$1" total="${2:-1}" matches
    for ((i=0;i<100;i++)); do
        matches="$(docker logs "$dtc" 2>&1 | grep -Fc "$pattern" || true)"
        if (( matches >= total )); then return; fi
        sleep .1
    done
    echo "Missing DTC event: $pattern" >&2
    return 1
}
start_test_emulator() {
    local mounts=()
    for path in emulator/models.json emulator/model_presets model_presets model_artifacts; do
        mounts+=(--mount "type=bind,source=$ROOT/$path,target=/opt/emulator/$path,readonly")
    done
    emulator="$(docker run -d "${common[@]}" --network "container:$dtc" \
        --tmpfs /tmp:exec,nosuid,nodev,mode=1777 "${mounts[@]}" "${DTC_TEST_EMULATOR_IMAGE:-dtc-fmu-runtime-emulator:dev}")"
}
stop_test_emulator() {
    docker stop -t 8 "$emulator" >/dev/null
    docker rm "$emulator" >/dev/null
    emulator=''
}
wait_dtc_log 'state="INITIALIZING"'
wait_dtc_log 'simulator-timing'
start_test_emulator
wait_dtc_log 'state="ACTIVE"'
wait_dtc_log 'DTC snapshot' 4
wait_dtc_log 'status="RUNNING"'
docker logs "$emulator" 2>&1 | grep '5 instances'
stop_test_emulator
wait_dtc_log 'reason="WATCHDOG"'
# One session now logs ACTIVE multiple times as simulation status changes.
previous="$(docker logs "$dtc" 2>&1 | grep -Fc 'state="ACTIVE"')"
start_test_emulator
wait_dtc_log 'state="ACTIVE"' "$((previous + 1))"
sleep .7
# The second session may exchange images but cannot silently resume.
test "$(docker logs "$dtc" 2>&1 | grep -Fc 'status="RUNNING"')" = 1
stop_test_emulator
docker stop -t 12 "$dtc" >/dev/null
docker logs "$dtc" 2>&1 | grep -E 'External model link|DTC snapshot|DTC stopped'
test "$(docker inspect -f '{{.State.ExitCode}}' "$dtc")" = 0
docker logs "$dtc" 2>&1 | grep 'DTC stopped' | grep -q 'profile_exit=0.*slave_exit=0'
if docker logs "$dtc" 2>&1 | grep -E 'Traceback|Runtime exited'; then exit 1; fi
echo 'DTC Docker loopback passed'
