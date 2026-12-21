# M3 Device Profile Runtime

[RF-028](../Doc/RF/RF-028-device-profile-runtime.md) runs the C++ EtherCAT Slave and the Python Device Profile Runtime in the `dtc-device-profile-runtime:m3` image. The local Unix socket carries snapshots and individual SDO requests. A separate [FMU Runtime Emulator](../emulator/README.md) hosts the behaviour models and exchanges UDP images with the runtime.

## Test without an EtherCAT cable

Run these commands from the repository root on Linux x86-64. The image build needs the two pinned Python images in [Dtc.Dockerfile](../docker/Dtc.Dockerfile), the KickCAT submodule, and the existing offline native build inputs. Place the three archives listed under `native_sources` in [dependency-inputs.json](../docker/dependency-inputs.json) in `docker/inputs/` and the pinned CMake wheel from [requirements-fmi.txt](../docker/requirements-fmi.txt) in `docker/wheels/`. The builder checks hashes and builds without network access.

```bash
bash scripts/docker/dtc/build.sh
bash scripts/docker/dtc/validate.sh
```

Validation uses a temporary store and the four Slave definitions in [the example](.env.example) unless a local `dtc/.env` exists. It needs no NIC, running emulator, local FMU, FMPy installation or Motion Server configuration. The build also runs the [frame, profile and UDP tests](../tests/dtc/) with the compiled Slave.

To test the two containers together, prepare the emulator image and its [default model files](../emulator/README.md), then run

```bash
bash scripts/docker/dtc/test.sh
```

The test starts a DTC with an inherited Unix socket in a private network namespace. A temporary emulator shares its loopback interface. Only the emulator mounts the FMUs. The test stops and recreates that emulator, checks the watchdog and a new session, then removes both containers. It never starts the physical Compose service.

## Configuration and the physical lab

The host [Compose project](../docker/compose.dtc.yaml) uses the name `dtc-m3`. The stage 5 lab has a dedicated `eno1` port. The production v1 service uses `enp1s0`. Confirm the Windows test master cable and port assignments before starting this stage. To prepare a local file without overwriting edits, use `cp -n dtc/.env.example dtc/.env`.

- Configure the axes through bus indices, names and linear or rotary modes. CPX bindings associate channels with named external instances. The example matches the three axes and two loaders in [models.json](../emulator/models.json).
- Select FMUs and presets in the emulator. The DTC rejects local model settings such as `DEVICE_SIMULATOR_AXIS_MODELS`.
- The lab launcher resolves the state path relative to `dtc/.env` and restricts it to a dedicated subdirectory under `build/rf028/`. Preserve it when cleaning build outputs. The default is `build/rf028/state`. The runtime stores one parameter file per axis and the C++ Slave stores PDO mappings under `pdo-mappings/`.
- The trial IPC period of 2,000 µs uses elapsed real time. The communication client sends one input image per accepted batch in an active session. Enable `DEVICE_SIMULATOR_DEBUG_LOGS` to inspect `ipc_batch`, `ipc_skipped`, `ipc_failures` and UDP image counts.
- The lab peer defaults to UDP 127.0.0.1 port 17027. The local IPC timeout is 100 ms. The external session watchdog is 500 ms. A missing peer allows EtherCAT initialization and local SDO access. Automatic reconnection does not authorize motion.

Use `bash scripts/docker/dtc/start.sh` only for the physical lab. Use `status.sh`, `logs.sh` and `stop.sh` in the same directory to operate this project. They work independently of edits to the device configuration.

## Current boundary

The stage 1–4 image exchanges I/O and drive data with the external endpoint. It keeps the latest completed Step as its target. Only the automated peer tests explicitly initialize and start a simulated run and advance targets. The product simulation clock follows in RF-031. A watchdog fault remains latched on the virtual drives across reconnects. Full recovery follows in RF-032. See the [test report](../Doc/Validation/RF-028/2026-12-21-runtime.md) for coverage and pending physical work.
