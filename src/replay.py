"""Exhaustive ordered fusion on per-rank traces. Times are milliseconds."""
from dataclasses import dataclass
from itertools import combinations
from math import ceil
from time import perf_counter

import numpy as np

from common import DESIGN


def layouts(n):
    for count in range(1, n + 1):
        for cuts in combinations(range(1, n), count - 1):
            ends = (0, *cuts, n)
            yield tuple(b - a for a, b in zip(ends, ends[1:]))


def q95(a):
    a = np.asarray(a)
    k = ceil(0.95 * len(a)) - 1
    return float(np.partition(a, k)[k])


@dataclass
class Trace:
    # ready[step,rank,tensor] from step start, already including forward;
    # service[step,count-1] is all-reduce time for count equal-sized tensors.
    ready: np.ndarray
    service: np.ndarray
    post: np.ndarray

    def checked(self):
        steps, _, n = self.ready.shape
        assert self.service.shape == (steps, n) and self.post.shape == (steps,)
        assert np.all(self.ready >= 0) and np.all(self.service > 0) and np.all(self.post >= 0)
        return self

    def save(self, path):
        np.savez_compressed(path, ready=self.ready, service=self.service, post=self.post)

    @classmethod
    def load(cls, path):
        with np.load(path) as f:
            return cls(**{k: f[k] for k in ("ready", "service", "post")}).checked()

    @classmethod
    def join(cls, traces):
        return cls(*(np.concatenate([getattr(t, k) for t in traces])
                     for k in ("ready", "service", "post")))


class Timeline:
    def __init__(self, trace):
        trace.checked()
        arrival = trace.ready.max(axis=1)
        self.n = arrival.shape[1]
        self.release = {(i, j): arrival[:, i:j].max(axis=1)
                        for i in range(self.n) for j in range(i + 1, self.n + 1)}
        self.service = trace.service
        self.post = trace.post
        self.last = arrival.max(axis=1)

    def run(self, plan):
        if not plan or min(plan) < 1 or sum(plan) != self.n:
            raise ValueError(f"invalid partition {plan}")
        done = np.zeros_like(self.post)
        start = 0
        for size in plan:
            end = start + size
            done = np.maximum(done, self.release[start, end]) + self.service[:, size - 1]
            start = end
        return done + self.post, done - self.last


def choose(trace, cap_layouts):
    """Marginal and mean-trace models take rank maxima before summarizing."""
    start_time = perf_counter()
    timeline = Timeline(trace)
    effective = trace.ready.max(axis=1, keepdims=True)
    mean = Timeline(Trace(effective.mean(axis=0, keepdims=True),
                          trace.service.mean(axis=0, keepdims=True),
                          np.array([trace.post.mean()])))
    marginal = Timeline(Trace(np.quantile(effective, .95, axis=0, keepdims=True, method="inverted_cdf"),
                              np.quantile(trace.service, .95, axis=0, keepdims=True, method="inverted_cdf"),
                              np.array([q95(trace.post)])))
    scores = {}
    for plan in layouts(timeline.n):
        times, _ = timeline.run(plan)
        scores[plan] = dict(tail=q95(times), empirical_mean=float(times.mean()),
                            mean_model=float(mean.run(plan)[0][0]),
                            marginal=float(marginal.run(plan)[0][0]))

    def best(metric, candidates):
        return min(candidates, key=lambda p: (round(scores[p][metric], 10), len(p), p))

    tail = best("tail", scores)
    selected = {m: best(m, scores) for m in ("tail", "empirical_mean", "mean_model", "marginal")}
    selected["same_k_mean"] = best("empirical_mean", [p for p in scores if len(p) == len(tail)])
    selected["default"] = tuple(cap_layouts["default"])
    selected["cap"] = best("tail", [tuple(v) for k, v in cap_layouts.items() if k != "default"])
    return selected, scores, perf_counter() - start_time


def synthetic(seed, steps, regime):
    """Paired balanced blocks retain identical sample means across jitter arms."""
    if steps % 10:
        raise ValueError("use complete ten-step strata")
    rng = np.random.default_rng(seed)
    n = DESIGN["n"]
    # A common background produces different independent blocks; it is identical
    # in the paired arms. The designated later rank keeps the max-rank mean fixed.
    layer_ms = np.array([.20, .26, .19, .24, .23, .19, .33, .26, .24, .21])
    increments = layer_ms * rng.uniform(.94, 1.06, (steps, n))
    fwd = rng.uniform(.83, .97, (steps, 1))
    post = rng.uniform(.12, .16, steps)
    def event():
        return np.concatenate([rng.permutation([1.] + [0.] * 9) for _ in range(steps // 10)])
    compute = event()
    link = event()
    strength = {"smooth": .03, "bursty": 1., "zero": 0., "saturated": 1.}[regime]
    extra = .105 + strength * 1.0 * (compute - .1)
    first = fwd + increments.cumsum(axis=1)
    second = first + .015
    second[:, DESIGN["compute_shock_tensor_zero_based"]:] += extra[:, None]
    # Both service slope and intercept fluctuate together; their sample means
    # are fixed across arms. Payload is 1 MiB per tensor on this graph.
    counts = np.arange(1, n + 1)
    service = (.30 + .165 * counts) * (1 + strength * .65 * (link - .1))[:, None]
    ready = np.stack([first, second], axis=1)
    if regime == "zero":
        ready[:] = ready.mean(axis=0)
        post[:] = post.mean()
    if regime == "saturated":
        # Slow link, negligible launch, always backlogged after the first issue.
        service = .00001 + 2.5 * counts * (1 + .65 * (link - .1))[:, None]
    return Trace(ready, service, post).checked()
