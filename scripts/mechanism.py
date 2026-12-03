"""Exploratory factorial replay, using the burst-arm layouts without refitting."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from common import ROOT, read_json, save_json
from evaluate import average, block, csv_write, differences
from replay import Timeline, Trace, choose


def main():
    cfg = read_json("configs/frozen.json")
    plans = cfg["simulation"]["bursty"]["plans"]
    seeds = cfg["simulation_test_seeds"]
    ix = np.random.default_rng(cfg["bootstrap_seed"]).integers(len(seeds), size=(cfg["bootstrap_replicates"],len(seeds)))
    rows = []
    discrepancy = {"ready_by_rank_ms": 0., "ready_max_rank_ms": 0., "service_by_size_ms": 0.}
    inputs = []
    for seed in seeds:
        pair = {k: Trace.load(ROOT / f"data/simulation-test/{k}-{seed}.npz") for k in ("smooth","bursty")}
        a,b = pair.values()
        for key, low, high in (("ready_by_rank_ms", a.ready, b.ready),
                               ("ready_max_rank_ms", a.ready.max(1), b.ready.max(1)),
                               ("service_by_size_ms", a.service, b.service)):
            discrepancy[key] = max(discrepancy[key], float(np.max(abs(low.mean(0) - high.mean(0)))))
        np.testing.assert_array_equal(a.post, b.post)
        inputs.append(pair)
    for ready in ("smooth", "bursty"):
        for link in ("smooth", "bursty"):
            sample = {m: [] for m in ["tail", "mean_model", "cap", "same_k_mean"]}
            for pair in inputs:
                t = Timeline(Trace(pair[ready].ready, pair[link].service, pair[ready].post))
                for m in sample:
                    sample[m].append(block(*t.run(plans[m])))
            for m in ("cap", "mean_model", "same_k_mean"):
                savings = differences(sample["tail"], sample[m], ix)["p95_saved_pct"]
                rows.append(dict(ready=ready, service=link, baseline=m, tail_ms=average(sample["tail"])["p95_ms"],
                            base_ms=average(sample[m])["p95_ms"], saved_pct=savings[0], lo95=savings[1], hi95=savings[2]))
    csv_write("mechanism.csv", rows)
    save_json("results/matched-means.json", discrepancy)
    # Information ablation. A controller sees only the mean effective release
    # profile but the identical distribution of link services and post time.
    # Both selections use the original development set; no test refitting.
    dev = Trace.load(ROOT / "data/development/simulation-bursty.npz")
    mean_ready = np.broadcast_to(dev.ready.max(1, keepdims=True).mean(0, keepdims=True),
                                 (len(dev.post), 1, dev.ready.shape[2]))
    caps = read_json("results/development.json")["caps"]
    blind, _, _ = choose(Trace(mean_ready, dev.service, dev.post), caps)
    selections = {"joint": plans["tail"], "mean_ready": blind["tail"]}
    sample = {m: [] for m in selections}
    for pair in inputs:
        t = Timeline(pair["bursty"])
        for m, plan in selections.items():
            sample[m].append(block(*t.run(plan)))
    save_json("results/readiness-ablation.json", {"plans": selections,
              "observed": {k: average(v) for k, v in sample.items()},
              "paired": differences(sample["joint"], sample["mean_ready"], ix)})
    return rows


if __name__ == "__main__":
    for result in main():
        print(result["ready"], result["service"], result["baseline"], round(result["saved_pct"], 3))
