# F-KR CMMT native FMUs

RF-022 ports the RF-015 kinematic drive to a common C++17 core (`drive.hpp`).
`fmi.cpp` exposes FMI 3.0 Co-Simulation. The artifacts contain a native Linux
x86-64 shared library and C++ sources, without a Python interpreter.

Use Linux x86-64 with the locked FMPy environment and g++ at the repository root.

```bash
python scripts/models/build-f-kr-cmmt-fmus.py --model-version 2
PYTHONPATH=src:. python -m unittest tests.integration.test_f_kr_fmu.FKrV2HomingTests tests.integration.test_f_kr_fmu.FKrV2ResetTests -v
```

The build defaults to v2. It runs core tests, validates FMI metadata and writes
deterministic archives and SHA-256 provenance in `model_artifacts/`. Both
`scripts/docker/build.sh` and `scripts/docker/start.sh --build` use the same
Dockerfile. Its tests and local Soft ESC runtime use the same v2 artifacts.
The external M3 Emulator chooses its FMUs through separate presets.
For the original deployed v1 sources use Git tag `f-kr-cmmt-v1`. An explicit
`--model-version 1` compatibility build requires unused output filenames.

- `FKrCmmtLinear-v2-linux.fmu` uses m, m/s and m/s².
- `FKrCmmtRotary-v2-linux.fmu` uses rad, rad/s and rad/s² with accumulated position.
- V2 exposes `quick_stop_mode`, `software_position_limit_min` and
  `software_position_limit_max`. V1 keeps the original filenames without
  `-v2` and the inputs `quick_stop_option`, `position_min` and `position_max`.
- Both v2 axes complete Homing after 100 ms of model time. With mode display 6,
  the completion mask is `(status_word & 0x3400) == 0x1400`. Releasing control
  bit 4 clears completion bit 12 and preserves reference bit 15. In PP, bit 12
  acknowledges a new set-point.
- Within each version the FMI variable names/types are identical. `modelDescription.xml` lists all inputs
  and outputs. Time is seconds. All inputs are sampled for each doStep.
- Step interval must be finite and in (0, 0.1] s. No event mode, early return,
  state serialization or Model Exchange is advertised.
- Instantiate/initialize starts disabled, at position/velocity zero, unreferenced.
  Mode requests are applied at standstill; accepted PP settings are latched.
- Disable cancels motion, preserves position/completed reference, requires new
  Enable and a fresh motion command. Controlword reset does not recreate FMU.
- A v2 drive in Fault accepts one reset per observed Controlword bit 7 rising
  edge. Each instance must sample Low first. An initial High, a held High and
  an edge outside Fault cannot reset a later Fault. Reset returns to Switch On
  Disabled. Release bit 7, then issue Shutdown, Switch On and explicit Enable.
  V1 retains its level-sensitive reset. Neither version clears an FMI failure
  through the Controlword.
- Unexpected FMI execution failure requires a fresh instance. Soft ESC currently
  performs this through manual container restart.

The FMU has no EtherCAT OD, mapping, file storage, logging/management API or
external fault injection input. The adapter handles raw-unit conversion and OD
command/readback effects. The core-only test can inject drive Fault internally;
this is not a public FMU variable. CMMT vendor-complete behavior, motor electrical
physics, torque/load simulation and realtime guarantees are outside this model.

Compare with frozen Python using
`PYTHONPATH=src:. python -m unittest tests.integration.test_f_kr_fmu -v`.
The comparison adjusts the frozen reference for the TD-010 Homing definitions
of B10 and B12 in mode 6. Status and mode must match at every tick. Numeric
feedback and target readback must stay within one raw OD LSB before and after
encoding.

## TD-006 Jog velocity settings

`jog_low_velocity` and `jog_high_velocity` are Float64 FMI inputs in m/s or
rad/s. Defaults are 0.010/0.020 m/s for Linear and 10/20 deg/s converted to
rad/s for Rotary. Both are finite, nonnegative magnitudes. The adapter exposes
CMMT REAL SDOs 0x2186:02 and :05 (m/s or deg/s), independent of integer OD
velocity resolution. They are SDO-only in this implementation; the existing PDO
mapping is unchanged.

The drive latches both values at an accepted Jog start. SDO changes are readable
and saveable immediately but do not alter that run's speeds, even when switching
Low/High during the run. Direction reversal alone does not start a new run.
Neutral direction, Halt, Stop, Disable, Quick Stop, Fault or a mode change clears
the run; existing deceleration and re-arm rules still apply. Zero is permitted
as a configured speed. Motion limits still constrain the selected speed, but
Profile Velocity no longer supplies explicit Low/High speeds.

Bit 11 selects Low and bit 12 selects High; the existing High precedence when
both are set is retained. Neither bit selects the legacy half-cap approximation,
latched for that run. Timed two-phase jogging and vendor-complete selector
semantics remain outside this change; do not claim equivalence to a full CMMT.

New F-KR snapshots use schema 4; schema 3 is rejected at startup. The existing
explicit offline storage migration tool can add the agreed defaults while
preserving other values and making a backup. No automatic migration occurs.
The frozen Python comparison configures matching High speed explicitly; the
new Jog SDO/latching behavior is tested independently in
`tests.integration.test_jog_speed` and `tests/integration/run_jog_sdo.py`.
