"""Repeat development, freeze and independent tests in a new private directory."""
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    run = ROOT / "tmp" / datetime.now().strftime("fresh-%Y%m%d-%H%M%S-%f")
    run.mkdir(parents=True,exist_ok=False)
    shutil.copytree(ROOT / "src",run / "src",ignore=shutil.ignore_patterns("__pycache__"))
    for name in ["configs","data","results","logs","scripts"]:
        (run / name).mkdir()
    for name in ["design.json","protocol.json"]:
        shutil.copyfile(ROOT / "configs" / name,run / "configs" / name)
    shutil.copyfile(ROOT / "scripts/mechanism.py",run / "scripts/mechanism.py")
    stages = [("hardware-probe", ["src/hardware.py","probe"]),
              ("hardware-calibration", ["src/hardware.py","calibration"]),
              ("development", ["src/develop.py"]),
              ("hardware-screen", ["src/hardware.py","screen"]),
              ("freeze", ["src/freeze.py"]),
              ("hardware-test", ["src/hardware.py","test"]),
              ("evaluation", ["src/evaluate.py","--generate"]),
              ("factorial", ["scripts/mechanism.py"])]
    print(run, flush=True)
    for name,args in stages:
        print(name,flush=True)
        with (run / "logs" / (name+".log")).open("wb") as log:
            subprocess.run([sys.executable,*args],cwd=run,stdout=log,stderr=subprocess.STDOUT,check=True)
    print(run / "results/evidence.json")


if __name__ == "__main__":
    main()
