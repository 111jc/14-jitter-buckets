"""Lock candidates, comparator, split and hashes before generating test data."""
import hashlib
from datetime import datetime, timezone

import numpy as np

from common import DESIGN as C, ROOT, read_json, save_json
from measure import hardware_steps
from replay import q95


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    if (ROOT / "configs/frozen.json").exists() or any((ROOT / "data/hardware").glob("test-*")):
        raise SystemExit("freeze already exists or held-out data are present; use the archived freeze for analysis")
    dev = read_json("results/development.json")
    rules = read_json("configs/protocol.json")
    frozen = {**rules, "frozen_at_utc": datetime.now(timezone.utc).isoformat(), "hardware": {}, "simulation": {}}
    groups, _ = hardware_steps("screen")
    info = read_json("data/hardware/screen-r0.json")
    report = {}
    for regime in C["regimes"]:
        def score(name):
            canonical = info[f"alias/{regime}/{name}"]
            return float(np.mean([q95(groups[regime, canonical, s][:, 0]) for s in C["hw_dev_seeds"]]))
        best_cap = min(C["cap_mib"], key=lambda i: (score(f"cap-{i}"), i))
        plans = dev["hardware"][regime]["plans"]
        specs = {m: plans[m] for m in ["tail", "empirical_mean", "mean_model", "marginal", "same_k_mean"]}
        specs.update(default="default", cap=best_cap)
        scores = {m: score(f"cap-{best_cap}" if m == "cap" else m) for m in specs}
        plans = dict(plans, cap=dev["caps"][str(best_cap)])
        frozen["hardware"][regime] = {"specs": specs, "plans": plans,
                                      "reference": min(rules["primary_comparators"], key=scores.get)}
        report[regime] = {"screen_p95_ms": scores, "caps_ms": {i: score(f"cap-{i}") for i in C["cap_mib"]}}
    for regime, item in dev["simulation"].items():
        frozen["simulation"][regime] = {"plans": item["plans"], "reference":
            min(rules["primary_comparators"], key=item["dev_p95_ms"].get)}
    save_json("results/screen.json", report)
    paths = [ROOT / name for name in ("configs/design.json", "configs/protocol.json", "results/development.json",
                                      "results/screen.json", "results/dev-candidates.csv")]
    paths += sorted((ROOT / "src").glob("*.py"))
    paths += sorted((ROOT / "data/development").glob("*.npz"))
    paths += sorted((ROOT / "data/hardware").glob("*"))
    frozen["development_sha256"] = {p.relative_to(ROOT).as_posix(): sha(p) for p in paths}
    save_json("configs/frozen.json", frozen)
    print(frozen["frozen_at_utc"], "SHA256", sha(ROOT / "configs/frozen.json"))
    for domain in ("simulation", "hardware"):
        for regime, item in frozen[domain].items():
            print(domain, regime, "reference", item["reference"], "candidate", item["plans"]["tail"])


if __name__ == "__main__":
    main()
