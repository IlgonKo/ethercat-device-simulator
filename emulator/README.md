# FMU Runtime Emulator

The RF-027 emulator runs Linux FMI 3.0 Co-Simulation models in place of the external Omniverse runtime during DTC development. The DTC peer and the emulator use the RF-026 UDP contract. This service has no EtherCAT interface, raw socket privileges or persistent device store.

## Run on Linux x86-64

Run the following commands from the repository root. The Docker build uses the pinned Python 3.12 slim image and the same hash-locked wheel set as the v1 build. Populate `docker/wheels/` first. For a connected preparation machine with pip, the wheel download command is:

```bash
python3 -m pip download --only-binary=:all: --platform manylinux2014_x86_64 \
  --python-version 312 --implementation cp --abi cp312 \
  -r docker/requirements-fmi.txt -d docker/wheels
```

On an offline machine, preload the base image by the digest in [Emulator.Dockerfile](../docker/Emulator.Dockerfile) and copy the locked wheels. Use trusted, Linux x86-64 FMU files from the project model build or delivery bundle in `model_artifacts/`. The Git checkout alone does not include the wheels or the FMUs. The container runs as UID/GID 65534, so the mounted files must be readable by that user.

| Configuration | Required FMUs |
| --- | --- |
| [models.json](models.json) — three F-KR linear drives and two loaders | `FKrCmmtLinear-v2-linux.fmu`, `SoftESCDoubleActingCylinder-fmi3-web.fmu` |
| [mixed.json](mixed.json) — F-KR linear, F-KR rotary, Copley, cylinder, analog delay | Both files above plus `FKrCmmtRotary-v2-linux.fmu`, `CopleyDriveSim-linux.fmu`, `SoftESCAnalogDelay-linux.fmu` |

```bash
bash scripts/docker/emulator/start.sh --build
bash scripts/docker/emulator/status.sh
bash scripts/docker/emulator/logs.sh
bash scripts/docker/emulator/stop.sh
```

Use `build.sh` to build separately. Use `start.sh` without `--build` to recreate the service with the local image. Recreating the service discards the current emulation session. Stop the test client first. The scripts select the Compose project `dtc-fmu-emulator` and the image `dtc-fmu-runtime-emulator:dev`. They operate independently of the v1 scripts. Stop, status and logs work even when the local configuration is malformed.

[RF-029](../Doc/RF/RF-029-cia402-drive-common-adapter.md) uses the F-KR v2 filenames and ports. Build both on a Linux host with the pinned FMI build tools using `python3 scripts/models/build-f-kr-cmmt-fmus.py --model-version 2`. The emulator image mounts these files at runtime. Rebuild the image after updating the wrapper. It checks the model identifier, instantiation token, 17 inputs, four outputs and physical units before loading the native library. Keep the axis mode in the DTC configuration consistent with each preset. Both modes use interface `0x0001`, so the session handshake cannot detect a mismatch between projects.

## Configuration

The scripts default to [emulator/.env.example](.env.example). For local overrides, copy it to `emulator/.env`. Paths are relative to the repository root. The container receives the model list, two preset directories and FMUs as read-only mounts. No host state or root `.env` is mounted. The FMU shared libraries are unpacked into temporary executable memory-backed storage.

The default published endpoint is **127.0.0.1 UDP 17027**. The process listens on all addresses inside its own container network. Leave the host binding on loopback for local tests. Health means the models loaded and the UDP socket opened. A client must still establish a session, optionally request a benchmark, initialize and explicitly start the simulation. The host reports a fixed communication step of 2 ms. EtherCAT operation and time gearing are outside this test.

## Validation

Run the isolated regression suite using the locally built image and all five FMUs. The test container has only loopback networking, loads the DTC peer as a test fixture and exits with a failure if any tests are skipped.

```bash
bash scripts/docker/emulator/test.sh
```

For an end-to-end check, run the mock DTC on the same Linux host with Python 3.10 or later. Use a fresh emulator without another client. The test executes simulated drive and I/O commands over loopback only. It consumes the session, so start a fresh service before the next test. The demo layout also accepts `--layout single` or `--layout three` to select a subset.

```bash
bash scripts/docker/emulator/start.sh
python3 scripts/validation/run-emulator-udp.py --layout demo --seconds 60
bash scripts/docker/emulator/stop.sh

EMULATOR_MODELS=emulator/mixed.json bash scripts/docker/emulator/start.sh
python3 scripts/validation/run-emulator-udp.py --layout mixed --seconds 300
bash scripts/docker/emulator/stop.sh
```

If the published port changes, pass the same value to the client with `--port`. The test measures 1,000 representative model steps, verifies a fresh operating generation, enables the drives and homes the F-KR axes. During the timed run it requests four 2 ms steps every 8 ms. It checks both PP endpoints, sensor feedback, analog values for the mixed layout, cumulative progress, faults and invalid frames. The final report separates preparation steps from the timed run. The largest observed lag includes feedback sampling and host scheduling. These results are functional checks, not a guaranteed real-time limit.

See [RF-027](../Doc/RF/RF-027-fmu-runtime-emulator.md) for the supported drive modes and implementation boundaries.
