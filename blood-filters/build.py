"""Check, test and build a local library from the pinned compiler. Offline."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import tempfile

from _blood import LIBRARY


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blood", default="blood", help="Path to the Blood 0.0.25 binary")
    args = parser.parse_args()
    exe = shutil.which(args.blood)
    if not exe:
        parser.error("Pass --blood with the path to the v0.0.25 executable")
    exe = Path(exe).resolve()
    root = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory() as temp:
        stage = Path(temp)
        for directory in ("home", "tmp", "native"):
            (stage / directory).mkdir()
        src = stage / "native"
        files = sorted((root / "native").glob("*.blood"))
        for path in files:
            shutil.copyfile(path, src / path.name)
        env = dict(os.environ, HOME=str(stage / "home"), BLOOD_DB=str(stage / "db"),
                   TMPDIR=str(stage / "tmp"))
        version = subprocess.check_output([exe, "--version"], env=env, cwd=src,
                                          stderr=subprocess.STDOUT, text=True).strip()
        if not re.match(r"^blood 0\.0\.25(\s|$)", version):
            parser.error("Needs Blood v0.0.25. Detected " + version)
        print(version, flush=True)
        for command in ["test", "check", "lint"]:
            subprocess.run([exe, command], cwd=src, env=env, check=True)
        binary = stage / LIBRARY.name
        header = stage / "libfilters.h"
        subprocess.run([exe, "build", "filters", "--release", "--emit", "cdylib",
                        "--emit-header", header, "-o", binary], cwd=src, env=env, check=True)
        LIBRARY.parent.mkdir(exist_ok=True)
        shutil.copyfile(binary, LIBRARY)
        shutil.copyfile(header, LIBRARY.with_name(header.name))
        meta = {"compiler": version, "binary_sha256": digest(LIBRARY),
                "source_sha256": {p.name: digest(p) for p in files},
                "architecture": platform.machine(), "mode": "release cdylib"}
        LIBRARY.with_name("build.json").write_text(json.dumps(meta, indent=2) + "\n")


if __name__ == "__main__":
    main()

