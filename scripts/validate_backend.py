"""Re-audit both ranks' logged inputs, collective layout and reference errors."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from common import DESIGN, read_json, save_json
from measure import paired_records


def main():
    probe = [read_json(f"data/hardware/probe-r{r}.json") for r in range(2)]
    graph = read_json("data/graph.json")
    ids = list(range(DESIGN["n"]))
    assert [p["id"] for p in graph["parameters_in_bucket_order"]] == ids
    assert all(p["bytes"] == 2**20 for p in graph["parameters_in_bucket_order"])
    counts = {}
    for stage in ["probe","calibration","screen","test"]:
        measured = 0
        for a,b in paired_records(stage):
            if a["kind"] != "step" or a["i"] < 0:
                continue
            for r in (a,b):
                assert r["start"] <= r["backward"] <= min(r["ready"]) <= max(r["ready"]) <= r["reduced"] <= r["end"]
            assert a["delay_ms"] == b["delay_ms"]
            orders = [[e[0] for e in r["collective"]] for r in (a,b)]
            assert orders[0] == orders[1]
            if stage != "calibration":
                assert [i for g in orders[0] for i in g] == ids
                for r in (a,b):
                    for group,issue,finish in r["collective"]:
                        assert max(r["ready"][i] for i in group) <= issue <= finish <= r["reduced"]
            measured += 1
        counts[stage] = measured
    grad = max(d[method]["grad_max_abs"] for d in probe for method in ("default","unequal"))
    weight = max(d[method]["weight_max_abs"] for d in probe for method in ("default","unequal"))
    assert all(d["sentinel_collectives"] == 2816 for d in probe)
    costs = read_json("results/costs.json")
    assert counts["test"] == costs["timed_physical_steps"]
    result = {"sentinel_layouts":512,"exact_sum_and_mean_bucket_calls_per_rank":2816,
              "native_reference_steps_per_layout":DESIGN["warmup"]+2,
              "native_reference_layouts":[probe[0][m]["observed"] for m in ("default","unequal")],
              "max_abs_gradient_difference":grad,"max_abs_weight_difference":weight,
              "rank_order_audited_steps":counts,"max_mean_rank_loss_difference":costs["max_mean_rank_loss_difference"]}
    save_json("results/correctness.json", result)
    print(result)


if __name__ == "__main__":
    main()
