"""Run offline tests in separate processes to isolate project imports."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
PROJECTS = ["fair-price","market-regimes","economic-filter","data-quality","blood-filters","jev"]


def main():
    for path in PROJECTS:
        print(f"\n{path}",flush=True)
        folder = ROOT/path
        if not any(folder.glob("test_*.py")):
            raise SystemExit(f"Missing test suite in {path}")
        subprocess.run([sys.executable,"-B","-m","unittest","discover","-q"],
                       check=True,cwd=folder,timeout=120)
    subprocess.run([sys.executable,"-B","results/verify.py"],
                   check=True,cwd=ROOT/"blood-filters",timeout=30)
    subprocess.run([sys.executable,"-B","crosscheck.py"],
                   check=True,cwd=ROOT,timeout=30)
    print("All local checks passed. Native comparisons require a Blood build. No Jev call was made.")


if __name__ == "__main__":
    main()
