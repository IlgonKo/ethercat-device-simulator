# F-KR CMMT native FMUs

RF-022 ports the RF-015 kinematic drive to a common C++17 core (`drive.hpp`).
`fmi.cpp` exposes FMI 3.0 Co-Simulation. The artifacts contain a native Linux
x86-64 shared library and C++ sources, without a Python interpreter.

Build in the standard Docker builder with `bash scripts/docker/build.sh`, or
with the locked FMPy environment and g++ using
`python scripts/models/build-f-kr-cmmt-fmus.py`.
The script compiles core fault tests, validates FMI metadata, creates deterministic
archives and writes source/artifact SHA-256 provenance alongside each artifact.

- `FKrCmmtLinear-linux.fmu`: position m, velocity m/s, acceleration m/s2.
- `FKrCmmtRotary-linux.fmu`: rad, rad/s, rad/s2; accumulated position, no modulo.
- FMI variable names/types are identical. `modelDescription.xml` lists all inputs
  and outputs. Time is seconds. All inputs are sampled for each doStep.
- Step interval must be finite and in (0, 0.1] s. No event mode, early return,
  state serialization or Model Exchange is advertised.
- Instantiate/initialize starts disabled, at position/velocity zero, unreferenced.
  Mode requests are applied at standstill; accepted PP settings are latched.
- Disable cancels motion, preserves position/completed reference, requires new
  Enable and a fresh motion command. Controlword reset does not recreate FMU.
- A drive Fault remains latched for every Controlword without bit 7 (Fault Reset),
  including Controlword 0. Reset returns to Switch On Disabled; Shutdown,
  Switch On and an explicit Enable are still required. This does not change the
  runtime guard's reset-edge checks or make FMI execution failure resettable.
- Unexpected FMI execution failure requires a fresh instance. Soft ESC currently
  performs this through manual container restart.

The FMU has no EtherCAT OD, mapping, file storage, logging/management API or
external fault injection input. The adapter handles raw-unit conversion and OD
command/readback effects. The core-only test can inject drive Fault internally;
this is not a public FMU variable. CMMT vendor-complete behavior, motor electrical
physics, torque/load simulation and realtime guarantees are outside this model.

Compare with frozen Python using
`PYTHONPATH=src:. python -m unittest tests.integration.test_f_kr_fmu -v`.
Discrete status/mode must match each tick; numeric feedback and target readback
must remain within one raw OD LSB, both before and after encoding.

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
