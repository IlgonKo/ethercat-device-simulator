"""RF-027: drive a fresh local Emulator via the RF-026 DTC peer. No fieldbus."""
import argparse
import json
import math
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from device_profile_runtime.communication.client import Client
from device_profile_runtime.communication.wire import (
    Command, CYLINDER, DELAY, DRIVE, MEASUREMENT, Result, Status,
)

LAYOUTS = {
    "demo": [(f"virtual-axis-{i}", DRIVE) for i in range(3)]
            + [("loader1", CYLINDER), ("loader2", CYLINDER)],
    "mixed": [("x", DRIVE), ("r", DRIVE), ("c", DRIVE),
              ("loader", CYLINDER), ("delay", DELAY)],
    "single": [("virtual-axis-0", DRIVE)],
    "three": [(f"virtual-axis-{i}", DRIVE) for i in range(3)],
}


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def drive(word, target=0., mode=1):
    return (word, mode, 2, target, 0., .04, 1., 1., 2., -.1, .1, .1, .1,
            .00001, .004, .01, .02)


def validate(client, layout, seconds):
    axes = sum(code == DRIVE for _, code in layout)
    idle = tuple({DRIVE: drive(0), CYLINDER: (0, 0), DELAY: (0,)}[code] for _, code in layout)

    def check():
        require(not client.stats["faults"], f"connection fault: {client.fault}")
        if client.latest:
            require(client.latest.status != Status.FAULT, f"execution fault: {client.latest.error}")
        if client.reply:
            require(client.reply.result in (Result.ACCEPTED, Result.COMPLETED), str(client.reply))

    def wait(predicate, rows=idle, target=0):
        timeout = time.monotonic() + 15
        while not predicate():
            check()
            require(time.monotonic() < timeout, f"timeout: {client.reply}, {client.latest}")
            client.cycle(rows, target)
            time.sleep(.004)
        check()

    wait(lambda: client.state == "ACTIVE")
    first = client.latest
    client.request(Command.BENCHMARK, steps=1000)
    wait(lambda: client.reply and client.reply.result == Result.COMPLETED)
    steps, micros = MEASUREMENT.unpack(client.reply.data)
    require(steps == 1000 and micros > 0, "incomplete benchmark")
    client.request(Command.INITIALIZE)
    wait(lambda: client.prepared)
    initialized = client.latest
    require(initialized.simulation_id != first.simulation_id and initialized.rows == first.rows
            and initialized.step == initialized.execution_us == 0, "initial state mismatch")
    client.request(Command.START)
    wait(lambda: client.clock_enabled)

    # Hold each command until all drives have acknowledged it. Only simulated
    # drives in this local fixture receive the generated rows.
    target = 0
    def exchange(drives, done):
        nonlocal target
        for _ in range(125):
            target += 4
            rows = tuple(drives) + idle[axes:]
            wait(lambda: client.latest.step >= target, rows, target)
            if all(done(i, row) for i, row in enumerate(client.latest.rows[:axes])):
                return
        raise RuntimeError(f"drive handshake failed: {client.latest}")

    for cw, state in ((6, 33), (7, 35), (15, 39)):
        exchange([drive(cw)] * axes, lambda _, row: row[0] & 0x6f == state)
    for cw in (15, 31, 15):
        exchange([drive(15) if name == "c" else drive(cw, mode=6)
                  for name, _ in layout[:axes]],
                 lambda i, row: layout[i][0] == "c" or
                 (row[1] == 6 and (row[0] & 0x3400) == (0x1400 if cw == 31 else 0x400)))
    exchange([drive(15)] * axes, lambda _, row: row[1] == 1 and not row[0] & 0x1000)

    base = target
    issued = True
    direction = 1
    moves = max_lag = 0
    previous = client.latest
    seen = [set() for _ in layout]
    cycles = seconds * 125
    start = time.monotonic()
    for tick in range(1, cycles + 1):
        last = client.latest
        check()
        require(client.clock_enabled and last.simulation_id == initialized.simulation_id,
                "lost RUNNING or changed simulation")
        require(previous.step <= last.step <= target and previous.execution_us <= last.execution_us,
                "invalid cumulative feedback")
        max_lag = max(max_lag, target - last.step)
        previous = last
        sw = [x[0] for x in last.rows[:axes]]
        require(all(w & 0x6f == 39 for w in sw), f"unexpected drive state {sw}")
        if issued and all(w & 0x1000 for w in sw):
            issued = False
        elif not issued and all(w & 0x1400 == 0x400 for w in sw):
            for row in last.rows[:axes]:
                require(math.isclose(row[2], direction * .002, abs_tol=1e-6) and row[3] == 0,
                        f"wrong PP endpoint: {row}")
            moves += 1
            issued = True
            direction *= -1
        rows = [drive(63 if issued else 15, direction * .002)] * axes
        for i, (_, code) in enumerate(layout[axes:], axes):
            seen[i].add(last.rows[i])
            high = (tick // 50 + i) % 2
            rows.append((high, 1-high) if code == CYLINDER else ((-321, 0, 321)[tick // 15 % 3],))
        target = base + tick * 4
        client.cycle(tuple(rows), target)
        time.sleep(max(0., start + tick * .008 - time.monotonic()))
        if tick % 7500 == 0:
            print(f"{tick // 125}s: {moves} PP completions, step {last.step}", flush=True)
    wait(lambda: client.latest.step == target, tuple(rows), target)
    require(moves >= seconds * 2, f"too few repeated PP completions: {moves}")
    for i, (_, code) in enumerate(layout[axes:], axes):
        expected = {(0, 1), (1, 0)} if code == CYLINDER else {(-321,), (0,), (321,)}
        require(expected <= seen[i], f"missing IO feedback {layout[i]}: {seen[i]}")
    require(not client.stats["invalid"] and not client.stats["send_errors"], str(client.stats))
    print(json.dumps(dict(seconds=round(time.monotonic()-start, 3), cycles=cycles,
                          benchmark_us=micros, steps=target-base, final_step=target,
                          simulation_id=initialized.simulation_id, pp_per_axis=moves,
                          max_observed_lag_steps=max_lag, faults=client.stats["faults"],
                          invalid=client.stats["invalid"], io=[sorted(s) for s in seen[axes:]])))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--layout", choices=LAYOUTS, default="demo")
    parser.add_argument("--seconds", type=int, default=10)
    parser.add_argument("--port", type=int, default=17027)
    args = parser.parse_args()
    if args.seconds < 2:
        parser.error("at least two seconds required")
    layout = LAYOUTS[args.layout]
    client = Client(layout)
    try:
        client.open()
        client.connect(("127.0.0.1", args.port))
        validate(client, layout, args.seconds)
    finally:
        client.close()


if __name__ == "__main__":
    main()
