"""Derive step metrics from both native rank logs without averaging ranks."""
from collections import defaultdict

import numpy as np

from common import records
from replay import Trace


def paired_records(stage):
    streams = [records(f"data/hardware/{stage}-r{r}.jsonl.gz") for r in range(2)]
    for a, b in zip(*streams, strict=True):
        keys = ("kind", "regime", "seed", "name", "i", "sweep", "mib")
        if any(a.get(k) != b.get(k) for k in keys) or (a["rank"], b["rank"]) != (0, 1):
            raise ValueError("rank logs do not match")
        yield a, b


def calibration():
    service = defaultdict(dict)
    traces = defaultdict(list)
    for a, b in paired_records("calibration"):
        start = min(a["start"], b["start"])
        if a["kind"] == "service":
            if a["sweep"] >= 0:
                service[a["sweep"]][a["mib"]] = (max(a["end"], b["end"]) - start) / 1e6
        elif a["i"] >= 0:
            ready = (np.array([a["ready"], b["ready"]], dtype=np.int64) - start) / 1e6
            post = (max(a["end"], b["end"]) - start) / 1e6 - ready.max()
            traces[a["regime"]].append((ready, post))
    costs = np.array([[s[k] for k in sorted(s)] for _, s in sorted(service.items())])
    return {regime: Trace(np.stack([r for r, _ in rows]), costs, np.array([p for _, p in rows])).checked()
            for regime, rows in traces.items()}


def metrics(a, b):
    start = min(a["start"], b["start"])
    end = max(a["end"], b["end"])
    ready = max(max(a["ready"]), max(b["ready"]))
    assert [c[0] for c in a["collective"]] == [c[0] for c in b["collective"]]
    done = max(c[2] for row in (a, b) for c in row["collective"])
    # Wall-clock union of outstanding collective intervals before all gradients
    # are ready on the slower rank. Require both ranks to have issued the bucket.
    intervals = sorted((max(c[1], d[1]), min(ready, max(c[2], d[2])))
                       for c, d in zip(a["collective"], b["collective"], strict=True))
    covered = 0
    frontier = start
    for left, right in intervals:
        covered += max(0, right - max(frontier, left))
        frontier = max(frontier, right)
    return ((end - start) / 1e6, max(0, done - ready) / 1e6, covered / 1e6,
            (a["loss"]+b["loss"]) / 2)


def hardware_steps(stage):
    groups = defaultdict(list)
    warm = defaultdict(list)
    for a, b in paired_records(stage):
        target = warm if a["i"] < 0 else groups
        target[a["regime"], a["name"], a["seed"]].append(metrics(a, b))
    return ({k: np.array(v) for k, v in groups.items()}, {k: np.array(v) for k, v in warm.items()})
