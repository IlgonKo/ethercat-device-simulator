"""Build a disposable test double from the v2 source shipped in the FMU.

Only this fourth, offline axis has instant Homing and a B14 fault stimulus.
The normal linear and rotary axes always use the original binaries.
"""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile


def substitute(path, before, after):
    data = path.read_text()
    if data.count(before) != 1:
        raise RuntimeError(f"unexpected probe source: {path.name}")
    path.write_text(data.replace(before, after))


with TemporaryDirectory() as folder, ZipFile("/input.fmu") as original:
    src = Path(folder)
    for name in original.namelist():
        if name.startswith("sources/") and not name.endswith("/"):
            (src / Path(name).name).write_bytes(original.read(name))
    substitute(src / "drive.hpp", "if(home_elapsed+1e-12<.1)return;", "")
    substitute(src / "fmi.cpp", "m->drive.step(h);",
               "if (m->drive.in.control_word & 0x4000) m->drive.state=fkr::Drive::Fault;"
               " m->drive.step(h);")
    binary = "FKrCmmtLinearV2.so"
    subprocess.run(["g++", "-std=c++17", "-O2", "-shared", "-fPIC",
                    "fmi.cpp", "unsupported.cpp", "-o", binary], cwd=src, check=True)
    with ZipFile("/out/Probe.fmu", "x") as probe:
        probe.writestr("modelDescription.xml", original.read("modelDescription.xml"))
        probe.write(src / binary, "binaries/x86_64-linux/" + binary)
