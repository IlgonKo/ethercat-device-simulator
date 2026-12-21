"""Launch the stand-alone external endpoint with exported EMULATOR_* settings."""
import os
import signal
import sys

from .configuration import ROOT, load_instances
from .host import Host


def main():
    env = os.environ
    try:
        specs = load_instances(
            env.get("EMULATOR_MODELS", ROOT / "emulator/models.json"),
            presets=env.get("EMULATOR_PRESETS", ROOT / "emulator/model_presets"),
            io_presets=env.get("EMULATOR_IO_PRESETS", ROOT / "model_presets"),
            artifacts=env.get("EMULATOR_ARTIFACTS", ROOT / "model_artifacts"))
        address = env.get("EMULATOR_HOST", "127.0.0.1"), int(env.get("EMULATOR_PORT", "17027"))
        with Host(specs) as host:
            for sig in (signal.SIGTERM, signal.SIGINT):
                signal.signal(sig, lambda *_: host.stop.set())
            ip, port = host.open(address)
            print(f"FMU Runtime Emulator ready on {ip}:{port} ({len(specs)} instances)", flush=True)
            host.serve()
    except Exception as exc:
        print(f"FMU Runtime Emulator failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
