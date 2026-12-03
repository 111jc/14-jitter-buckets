"""Rebuild every calibration trace and reselect layouts without writing the freeze."""
import csv
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from common import DESIGN as C, ROOT, read_json
from measure import calibration, hardware_steps
from replay import Trace, choose, q95, synthetic


def main():
    frozen = read_json("configs/frozen.json")
    archive = read_json("results/development.json")
    probe = read_json("data/hardware/probe-r0.json")
    caps = {k:v["observed"] for k,v in probe.items() if k=="default" or k.isdigit()}
    assert caps == archive["caps"]
    with (ROOT/"results/dev-candidates.csv").open(encoding="utf-8",newline="") as f:
        audit = {(r["domain"],r["regime"],tuple(map(int,r["sizes"].split("/")))):r for r in csv.DictReader(f)}
    checked = 0
    backends = calibration()
    for domain in ("hardware","simulation"):
        for regime, frozen_item in frozen[domain].items():
            if domain == "hardware":
                built = backends[regime]
            else:
                built = Trace.join([synthetic(s,C["sim_dev_steps_per_seed"],regime) for s in C["sim_dev_seeds"]])
            saved = Trace.load(ROOT/f"data/development/{domain}-{regime}.npz")
            for k in ("ready","service","post"):
                np.testing.assert_array_equal(getattr(built,k),getattr(saved,k))
            selected, scores, _ = choose(built,caps)
            item = archive[domain][regime]
            assert {k:list(v) for k,v in selected.items()} == item["plans"]
            for p, score in scores.items():
                row = audit[domain,regime,p]
                expected = [float(row[k]) for k in ("tail_ms","sample_mean_ms","mean_model_ms","marginal_ms")]
                np.testing.assert_allclose(list(score.values()),expected,atol=1e-10,rtol=0)
                checked += 1
            if domain == "simulation":
                primary = min(frozen["primary_comparators"],key=lambda m:scores[selected[m]]["tail"])
                assert primary == frozen_item["reference"] and item["plans"] == frozen_item["plans"]
    sheet,_ = hardware_steps("screen")
    alias = read_json("data/hardware/screen-r0.json")
    for regime,item in frozen["hardware"].items():
        def wall(name):
            canonical = alias[f"alias/{regime}/{name}"]
            return np.mean([q95(sheet[regime,canonical,s][:,0]) for s in C["hw_dev_seeds"]])
        cap = min(C["cap_mib"],key=lambda k:(wall(f"cap-{k}"),k))
        assert item["specs"]["cap"] == cap
        assert item["plans"] == dict(archive["hardware"][regime]["plans"],cap=caps[str(cap)])
        ref = min(frozen["primary_comparators"],key=lambda m:wall(f"cap-{cap}" if m=="cap" else m))
        assert item["reference"] == ref
    print(f"{checked} development candidate rows, all calibrated layouts and native reference selections verified.")


if __name__ == "__main__":
    main()
