"""Recompute the reported evidence from archived raw data. Requires NumPy only."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from common import read_json
from replay import synthetic, Trace


def hash_bytes(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def result_hash(path):
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def main():
    manifest = read_json("data/checksums.json")
    for filename, digest in manifest.items():
        if hash_bytes(ROOT / filename) != digest:
            raise ValueError(f"input checksum mismatch: {filename}")
    frozen = read_json("configs/frozen.json")
    for filename, digest in frozen["development_sha256"].items():
        if hash_bytes(ROOT / filename) != digest:
            raise ValueError(f"development freeze mismatch: {filename}")
    for regime in frozen["simulation"]:
        for seed in frozen["simulation_test_seeds"]:
            t = synthetic(seed, frozen["simulation_test_steps"], regime)
            raw = Trace.load(ROOT / f"data/simulation-test/{regime}-{seed}.npz")
            for k in ("ready", "service", "post"):
                np.testing.assert_array_equal(getattr(t,k), getattr(raw,k))
    for args in [["-m","unittest","discover","-s","tests","-v"],["tests/check_lean.py"],["scripts/check_selection.py"],
                 ["src/evaluate.py"],["scripts/validate_backend.py"],["scripts/mechanism.py"],
                 ["scripts/paper_data.py"],["scripts/retest.py"]]:
        subprocess.run([sys.executable,*args],cwd=ROOT,check=True)
    locked = read_json("results/reproduction-sha256.json")
    for filename,digest in locked.items():
        if result_hash(ROOT / filename) != digest:
            raise ValueError(f"derived output differs: {filename}")
    print(f"Verified {len(manifest)} inputs, all synthetic arrays, {len(locked)} regenerated result files.")


if __name__ == "__main__":
    main()
