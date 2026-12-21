#!/usr/bin/env bash
# Mount the peer and fixtures only for tests. Exercise the installed emulator
# in a separate network namespace without publishing a port.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/../../.."
mounts=()
for path in tests/__init__.py tests/m3 src/device_profile_runtime emulator/models.json \
    emulator/mixed.json emulator/model_presets model_presets model_artifacts; do
    mounts+=(--mount "type=bind,source=$PWD/$path,target=/opt/emulator/$path,readonly")
done
docker run --rm --pull never --network none --read-only --cap-drop ALL \
    --security-opt no-new-privileges:true --tmpfs /tmp:exec,nosuid,nodev,mode=1777 \
    "${mounts[@]}" --entrypoint python dtc-fmu-runtime-emulator:dev -c '
import sys, unittest
suite = unittest.defaultTestLoader.discover("tests/m3", top_level_dir=".")
result = unittest.TextTestRunner(verbosity=2).run(suite)
sys.exit(not result.wasSuccessful() or not result.testsRun or bool(result.skipped))
'
