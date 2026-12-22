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
- The IPC period defaults to 2 ms of elapsed real time. Set `DEVICE_SIMULATOR_IPC_PERIOD_US` to a positive interval in microseconds to override it. Omitting the setting uses 2,000 µs. The EtherCAT cycle, Simulation Step and Time Gear remain independent of this interval. The communication client sends one input image per accepted batch in an active session. Enable `DEVICE_SIMULATOR_DEBUG_LOGS` to inspect `ipc_batch`, `ipc_skipped`, `ipc_failures` and UDP image counts.
- The lab peer defaults to UDP 127.0.0.1 port 17027. The local IPC timeout is 100 ms. The external session watchdog is 500 ms. A missing peer allows EtherCAT initialization and local SDO access. Automatic reconnection does not authorize motion.

Use `bash scripts/docker/dtc/start.sh` only for the physical lab. Use `status.sh`, `logs.sh` and `stop.sh` in the same directory to operate this project. They work independently of edits to the device configuration.

## Windows Motion Server lab profile

Use a separate Motion Server configuration and set `PYSOEM_INTERFACE` to the Windows NIC wired directly to the lab port. The following values match [the DTC example](.env.example). Set the CPX module index stride explicitly so the second module starts at the index expected by the fixed PDO layout.

```ini
MOTION_SERVER_BUS=0: axis:cmmt-as, 1: axis:cmmt-as, 2: axis:cmmt-as, 3: io:cpx_ap_i_ec:io0
MOTION_SERVER_IO_io0_MODULES=1: DO:8, 2: DI:8
MOTION_SERVER_IO_io0_MODULE_PDO_INDEX_STRIDE=0x0010
PYSOEM_CYCLE_TIME=0.004
PYSOEM_DC_ENABLED=0
```

Expect four slaves in OP and a working counter of 12. The test endpoint can establish a session while simulation remains at Step 0. In that case the drives stay at `0x0040` and the initial drive state checks in Motion Server report warnings. An EtherCAT OP state alone does not confirm that the drives can move.

## CiA 402 drive inputs and feedback

The [RF-029 adapter](../Doc/RF/RF-029-cia402-drive-common-adapter.md) converts OD values to SI units, including degrees to radians for rotary axes. Match the axis mode to the [emulator preset](../emulator/README.md). The name and drive interface alone cannot distinguish the two physical dimensions.

For a running simulation, a new Controlword bit 7 rising edge seen in an active axis snapshot produces at least 100 ms High followed by at least 100 ms Low on the external image. The original OD and all other bits retain the master's values. An edge during either interval is discarded. A held High cannot retrigger a reset. A new session, disabled axis image or communication fault cancels the hold. Check the fault before issuing a fresh request. The runtime forwards the latest valid Statusword without a delay on bit 15. Homing completion uses the current mode and bits 13, 12 and 10.

### Offline drive tests

With the emulator files and build inputs ready, run the [RF-029 suite](../scripts/docker/dtc/test-drive.sh) from the repository root. It builds disposable images and uses isolated loopback UDP and an offline EtherCAT master. The fourth axis uses a temporary FMU built from the linear v2 source for one-step Homing and fault injection. The installed FMUs stay unchanged.

```bash
bash scripts/docker/dtc/test-drive.sh
```

To exercise the TD-061 Homing handlers, set `RF029_MOTION_SERVER_ROOT` to an absolute path to a compatible Motion Server checkout and repeat the command. The script mounts five source packages read-only and supplies a test session and PDO boundary. It does not start the server or use a physical NIC.

With that variable set, run `bash scripts/docker/dtc/test-drive.sh --stall-release` separately to check a forced previous mode of Homing with a delayed B4 release. This reproduces a premature completion on Motion Server `6d68ef6` and exits with a failure. PP and PV restoration are covered by the regular run. See the [test report](../Doc/Validation/RF-029/2026-12-21-docker-drive.md).

## Modular Remote I/O

The [two-station example](remote-io.env.example) connects two cylinders and two analog delays to [four emulator instances](../emulator/remote-io.json). Each CPX station has DI8 in slot 1, DO8 in slot 2 and AIO 4/4 in slot 3. Channel numbering starts at zero.

DTC validates all stations together. Bind both `extend` and `retract` to DO channels for every referenced cylinder. Bind `command` to an AO channel for each delay. Feedback channels are optional. Each signal and each channel can appear only once. A missing required input prevents startup even if only feedback is mapped. Unbound channels can remain in the station. The emulator selects FMUs and presets.

When a station leaves OP, only its mapped DO and AO inputs become OFF and raw zero. Models continue to advance. A station needs a new full RxPDO in OP before its outputs become active again.

### Offline I/O test

Place `SoftESCDoubleActingCylinder-fmi3-web.fmu` and `SoftESCAnalogDelay-linux.fmu` in `model_artifacts/` and prepare the [emulator build inputs](../emulator/README.md). Run the [RF-030 suite](../scripts/docker/dtc/test-io.sh) from the repository root.

```bash
bash scripts/docker/dtc/test-io.sh
```

The test uses isolated containers, a socket-based EtherCAT master and the real FMUs. It supplies the cumulative target Step and checks both crossed analog channels after each 2 ms of model time. See the [validation report](../Doc/Validation/RF-030/2026-12-22-remote-io.md).

## Shared simulation time

Use the [mixed DTC configuration](time-gear.env.example) with the [matching emulator layout](../emulator/time-gear.json) for the [RF-031 test](../Doc/Validation/RF-031/2026-12-22-time-gear.md). Rebuild both images from the same branch if a preset is rejected. Run the isolated test from the repository root with `bash scripts/docker/dtc/test-time.sh`. The script creates disposable images and uses no physical NIC.

DTC benchmarks a new configuration for 1,000 shared steps, initializes the models and verifies zero operating counters. On ordinary startup, it requests START at 1x if supported. Both START completion and RUNNING feedback are required. A limit below 1x leaves the clock at READY until a supported ratio is requested. A limit below 0.1x blocks operation.

Use the shared SDO `0x5F00` on any virtual drive or CPX in this DTC. Write a UINT32 to subindex 1 in increments of 10. Values 50, 100 and 200 request 0.5x, 1x and 2x. Read applied, maximum and achieved ratios from subindices 2, 3 and 4. Check subindex 5 (UINT16) for status 0 NOT_READY, 1 BENCHMARKING, 2 READY, 3 APPLYING, 4 RUNNING or 5 FAULT. A successful write confirms acceptance. Wait for RUNNING and the expected applied ratio. EtherCAT, watchdogs and the B7 hold keep real time.

Set `DEVICE_SIMULATOR_MODEL_BACKEND` to `emulator` (default) or `omniverse`. Each has a separate record under `simulation_time/` in the DTC state directory. Ordinary startup reuses a matching result and resets the requested ratio to 1x. For an FMU or PC replacement under the same names, use `bash scripts/docker/dtc/start.sh --benchmark` in the physical lab. This recreates the DTC container. It runs one measurement and stays READY. Use a subsequent ordinary startup for operation.

## Current boundary

DTC advances a shared 2 ms clock and sends cumulative targets over UDP. A target still outstanding after 100 ms raises a warning. Continuous lag for one second latches a model execution fault. An explicit external fault triggers it immediately. Watchdog expiry is tracked separately. A fault freezes time progression across all virtual devices. Reconnection does not clear the fault. Full recovery follows in RF-032. See the [automated tests](../Doc/Validation/RF-028/2026-12-21-runtime.md) and [physical EtherCAT results](../Doc/Validation/RF-028/2026-12-21-physical.md) for scope and measurements.
