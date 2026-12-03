import csv
from common import DESIGN as C, ROOT, read_json, save_json
from measure import calibration
from replay import Trace, choose, synthetic


def main():
    probe = read_json("data/hardware/probe-r0.json")
    caps = {k: v["observed"] for k, v in probe.items() if k == "default" or k.isdigit()}
    data = ROOT / "data/development"
    data.mkdir(parents=True, exist_ok=True)
    report = {"caps": caps, "simulation": {}, "hardware": {}}
    with (ROOT / "results/dev-candidates.csv").open("w", encoding="utf-8", newline="") as f:
        rows = csv.writer(f)
        rows.writerow(["domain", "regime", "sizes", "tail_ms", "sample_mean_ms", "mean_model_ms", "marginal_ms"])
        for domain, traces in [("simulation", {m: Trace.join([synthetic(s, C["sim_dev_steps_per_seed"], m)
                                      for s in C["sim_dev_seeds"]]) for m in (*C["regimes"], "zero", "saturated")}),
                               ("hardware", calibration())]:
            for regime, trace in traces.items():
                trace.save(data / f"{domain}-{regime}.npz")
                selected, scores, elapsed = choose(trace, caps)
                report[domain][regime] = {"plans": selected, "dev_p95_ms": {m: scores[p]["tail"]
                                              for m, p in selected.items()}, "search_seconds": elapsed}
                for p, s in scores.items():
                    rows.writerow([domain, regime, "/".join(map(str, p)), *s.values()])
    save_json("results/development.json", report)
    for domain in ["simulation", "hardware"]:
        for regime, r in report[domain].items():
            print(domain, regime, {m: (v, round(r["dev_p95_ms"][m], 3)) for m, v in r["plans"].items()})


if __name__ == "__main__":
    main()
