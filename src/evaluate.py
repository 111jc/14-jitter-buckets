"""Paired held-out experiment. --generate creates new synthetic test traces."""
import argparse
import csv
from collections import defaultdict

import numpy as np

from common import DESIGN as C, ROOT, read_json, save_json
from measure import hardware_steps, paired_records
from replay import Timeline, Trace, q95, synthetic

METHODS = ["default", "cap", "mean_model", "empirical_mean", "same_k_mean", "marginal", "tail"]
BATCH = C["world"] * C["local_batch"]


def csv_write(name, rows):
    with (ROOT / "results" / name).open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def block(times, exposed, overlap=None):
    return dict(p95_ms=q95(times), median_ms=float(np.median(times)),
                mean_ms=float(np.mean(times)), exposed_p95_ms=q95(exposed),
                overlap_mean_ms=float(np.mean(overlap)) if overlap is not None else None)


def average(rows):
    metrics = {k: np.mean([r[k] for r in rows]) for k in rows[0] if rows[0][k] is not None}
    metrics["samples_s"] = BATCH * 1000 / metrics["mean_ms"]
    return {k: float(v) for k, v in metrics.items()}


def differences(m, b, indices):
    # Positive savings (absolute/relative) and throughput gain favor the candidate.
    # Median change is positive for slower steps. CIs resample paired blocks.
    def calc(ix):
        a = np.stack([np.array([r[k] for r in m])[ix].mean(axis=-1)
                      for k in ("p95_ms", "median_ms", "mean_ms")])
        ref = np.stack([np.array([r[k] for r in b])[ix].mean(axis=-1)
                        for k in ("p95_ms", "median_ms", "mean_ms")])
        return [ref[0]-a[0], 100*(1-a[0]/ref[0]), 100*(a[1]/ref[1]-1), 100*(ref[2]/a[2]-1)]
    names = ["p95_saved_ms", "p95_saved_pct", "median_change_pct", "throughput_change_pct"]
    return {k: [float(v), *np.quantile(draw, [.025, .975]).tolist()]
            for k, v, draw in zip(names, calc(np.arange(len(m))), calc(indices), strict=True)}


def main(generate=False, sim_only=False):
    cfg = read_json("configs/frozen.json")
    by_block = defaultdict(dict)
    traces_dir = ROOT / "data/simulation-test"
    if generate:
        traces_dir.mkdir(parents=True, exist_ok=True)
    for regime, item in cfg["simulation"].items():
        for seed in cfg["simulation_test_seeds"]:
            path = traces_dir / f"{regime}-{seed}.npz"
            if generate:
                synthetic(seed, cfg["simulation_test_steps"], regime).save(path)
            trace = Trace.load(path)
            assert len(trace.post) == cfg["simulation_test_steps"]
            timeline = Timeline(trace)
            for name, plan in item["plans"].items():
                times, exp = timeline.run(plan)
                by_block["simulation", regime, name][seed] = block(times, exp)
    if sim_only:
        print("Stored held-out synthetic traces:", len(list(traces_dir.glob("*.npz"))))
        return
    groups, warm = hardware_steps("test")
    alias = read_json("data/hardware/test-r0.json")
    for regime, item in cfg["hardware"].items():
        for name in item["specs"]:
            key = alias[f"alias/{regime}/{name}"]
            for seed in cfg["hardware_test_seeds"]:
                steps = groups[regime, key, seed]
                assert len(steps) == cfg["hardware_test_steps"]
                by_block["hardware", regime, name][seed] = block(steps[:, 0], steps[:, 1], steps[:, 2])
    per_block, summary, paired = [], [], []
    evidence = {}
    for domain in ("simulation", "hardware"):
        for regime, item in cfg[domain].items():
            ref = item["reference"]
            group = {k: list(by_block[domain, regime, k].values()) for k in METHODS}
            n = len(group["tail"])
            ix = np.random.default_rng(cfg["bootstrap_seed"]).integers(n, size=(cfg["bootstrap_replicates"], n))
            for name, data in group.items():
                for seed, row in by_block[domain, regime, name].items():
                    per_block.append(dict(domain=domain, regime=regime, method=name, seed=seed, **row))
                avg = average(data)
                summary.append({"domain": domain, "regime": regime, "method": name,
                                "sizes": "/".join(map(str, item["plans"][name])),
                                **avg, "overlap_mean_ms": avg.get("overlap_mean_ms")})
                change = differences(group["tail"], data, ix)
                flattened = {f"{k}_{stat}": v for k, interval in change.items()
                             for stat, v in zip(("estimate","lo95","hi95"), interval, strict=True)}
                paired.append(dict(domain=domain, regime=regime, baseline=name, primary=name == ref, **flattened))
                if name == ref:
                    passed = (change["p95_saved_pct"][1] >= cfg["minimum_p95_reduction_percent"]
                              and change["median_change_pct"][2] <= cfg["maximum_median_increase_percent"]
                              and change["throughput_change_pct"][1] >= -cfg["maximum_throughput_loss_percent"])
                    evidence[f"{domain}/{regime}"] = dict(reference=ref, candidate=average(group["tail"]),
                        reference_metrics=avg, comparison=change, passes_rule=bool(passed))
    csv_write("blocks.csv", per_block)
    csv_write("methods.csv", summary)
    csv_write("paired.csv", paired)
    # Audit observed bytes, parameter order, losses, and warm-up outside test windows.
    loss_diff = 0.
    for regime in C["regimes"]:
        for seed in cfg["hardware_test_seeds"]:
            arrays = [arr[:, 3] for (r, _, s), arr in groups.items() if r == regime and s == seed]
            loss_diff = max(loss_diff, float(np.max(np.ptp(np.stack(arrays),axis=0))))
    physical_steps = 0
    for a, b in paired_records("test"):
        if a["i"] < 0:
            continue
        ids = [e[0] for e in a["collective"]]
        assert ids == [e[0] for e in b["collective"]]
        assert [i for bucket in ids for i in bucket] == list(range(C["n"]))
        assert [len(bucket) for bucket in ids] == cfg["hardware"][a["regime"]]["plans"][a["name"]]
        physical_steps += 1
    cold = {k: v["setup_ms"] for k, v in alias.items() if isinstance(v, dict)}
    costs = {"timed_physical_steps": physical_steps, "logical_hardware_method_steps":
             2 * len(METHODS) * len(cfg["hardware_test_seeds"]) * cfg["hardware_test_steps"],
             "max_mean_rank_loss_difference": loss_diff, "eager_compile_ms": 0,
             "warmup_ms_per_condition_mean": float(np.mean([rows[:,0].sum() for rows in warm.values()])),
             "setup_ms_rank0_median": float(np.median(list(cold.values()))),
             "setup_ms_rank0_max": float(max(cold.values()))}
    service = defaultdict(list)
    for a, b in paired_records("calibration"):
        if a["kind"]=="service" and a["sweep"]>=0:
            service[a["mib"]].append((max(a["end"],b["end"])-min(a["start"],b["start"]))/1e6)
    csv_write("gloo-service.csv", [dict(mib=k, median_ms=float(np.median(v)), p95_ms=q95(v),
                       median_payload_GB_s=k*2**20/np.median(v)/1e6) for k,v in sorted(service.items())])
    save_json("results/evidence.json", evidence)
    save_json("results/costs.json", costs)
    for k,v in evidence.items():
        print(k, v["reference"], "p95 savings % [95% CI]",
              np.round(v["comparison"]["p95_saved_pct"],3), "all gates", v["passes_rule"])
    print(costs)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", action="store_true")
    p.add_argument("--sim-only", action="store_true")
    a = p.parse_args()
    main(a.generate, a.sim_only)
