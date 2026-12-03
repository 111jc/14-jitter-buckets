"""Instrument the native PyTorch reducer on two same-host Gloo ranks (CPU)."""
import argparse
import gzip
import itertools
import os
import random
import socket
import time
from datetime import timedelta

import numpy as np
import torch
import torch.distributed as dist
import torch.multiprocessing as mp
from torch import nn
from torch.distributed.algorithms.ddp_comm_hooks.default_hooks import allreduce_hook
from torch.nn.parallel import DistributedDataParallel as DDP

from common import DESIGN as C, ROOT, put_line, read_json, save_json
from replay import layouts

clock = time.perf_counter_ns
TIMEOUT = timedelta(seconds=90)


class Chain(nn.Module):
    def __init__(self):
        super().__init__()
        self.layers = nn.ModuleList(nn.Linear(C["width"], C["width"], bias=False) for _ in range(C["n"]))

    def forward(self, x):
        for layer in self.layers:
            x = x + 0.125 * torch.tanh(layer(x))
        return x


def batch_stream(seed, rank, steps):
    generator = torch.Generator().manual_seed(seed * 31 + rank)
    shape = (steps, C["local_batch"], C["width"])
    return torch.randn(shape, generator=generator), torch.randn(shape, generator=generator)


class Probe:
    def __init__(self, model, rank):
        self.rank = rank
        self.ids = {id(p): i for i, p in enumerate(reversed(list(model.parameters())))}
        self.delay = 0.
        for p in model.parameters():
            p.register_hook(self.ready_hook(self.ids[id(p)]))

    def reset(self, delay):
        self.ready = [0] * C["n"]
        self.collectives = []
        self.delay = delay

    def ready_hook(self, idx):
        def hook(gradient):
            if idx == C["compute_shock_tensor_zero_based"] and self.rank == 1 and self.delay > 0:
                time.sleep(self.delay / 1000)
            self.ready[idx] = clock()
            return gradient
        return hook


def observed_reduce(state, bucket):
    ids = [state.ids[id(p)] for p in bucket.parameters()]
    entry = [ids, clock(), None]
    state.collectives.append(entry)
    pending = allreduce_hook(None, bucket)
    def finish(fut):
        value = fut.value()
        entry[2] = clock()
        return value
    return pending.then(finish)


def make_model(rank, seed, spec):
    torch.manual_seed(seed)
    model = Chain()
    probe = Probe(model, rank)
    start = clock()
    if spec is None:
        wrapped = model
    else:
        opts = {} if spec == "default" else ({"bucket_cap_mb": int(spec)} if isinstance(spec, int)
                                              else {"bucket_cap_mb_list": list(spec)})
        wrapped = DDP(model, broadcast_buffers=False, **opts)
        wrapped.register_comm_hook(probe, observed_reduce)
    optimizer = torch.optim.SGD(model.parameters(), lr=C["learning_rate"], foreach=False)
    return wrapped, model, probe, optimizer, (clock() - start) / 1e6


def delays(seed, count, regime):
    if regime == "smooth":
        return [.1 * C["hardware_shock_ms"]] * count
    r = random.Random(seed)
    values = []
    while len(values) < count:
        group = [C["hardware_shock_ms"]] + [0.] * 9
        r.shuffle(group)
        values.extend(group)
    return values[:count]


def run_steps(rank, seed, spec, regime, steps, name, dest, *, check_reference=False):
    warm = C["warmup"]
    net, model, probe, optim, setup_ms = make_model(rank, seed, spec)
    x, y = batch_stream(seed, rank, steps + warm)
    pause = [0.] * warm + delays(seed + 4400, steps, regime)
    reference = None
    if check_reference:
        torch.manual_seed(seed)
        reference = Chain()
        refopt = torch.optim.SGD(reference.parameters(), lr=C["learning_rate"], foreach=False)
        otherx, othery = batch_stream(seed, 1 - rank, steps + warm)
    grad_diff = weight_diff = 0.
    for i, delay in enumerate(pause):
        probe.reset(delay)
        dist.barrier()
        start = clock()
        optim.zero_grad(set_to_none=True)
        loss = (net(x[i]) - y[i]).square().mean()
        bw = clock()
        loss.backward()
        reduced = clock()
        optim.step()
        end = clock()
        if not all(probe.ready) or any(e[2] is None for e in probe.collectives):
            raise RuntimeError("incomplete timestamp")
        if reference is not None:
            refopt.zero_grad(set_to_none=True)
            rx, ry = torch.cat([x[i], otherx[i]]), torch.cat([y[i], othery[i]])
            (reference(rx) - ry).square().mean().backward()
            refopt.step()
            for p, ref in zip(model.parameters(), reference.parameters(), strict=True):
                grad_diff = max(grad_diff, (p.grad - ref.grad).abs().max().item())
                weight_diff = max(weight_diff, (p - ref).abs().max().item())
                torch.testing.assert_close(p.grad, ref.grad, atol=1e-7, rtol=2e-5)
                torch.testing.assert_close(p, ref, atol=1e-7, rtol=2e-5)
        ids = [ids for ids, _, _ in probe.collectives]
        if spec is not None and i >= warm:
            if list(itertools.chain.from_iterable(ids)) != list(range(C["n"])):
                raise RuntimeError(f"ordered coverage mismatch {ids}")
            if isinstance(spec, (tuple, list)) and [len(g) for g in ids] != list(spec):
                raise RuntimeError(f"requested {spec}, observed {ids}")
        put_line(dest, dict(kind="step", rank=rank, seed=seed, regime=regime, name=name,
                            i=i-warm, delay_ms=delay, start=start, backward=bw, ready=probe.ready,
                            collective=probe.collectives, reduced=reduced, end=end, loss=loss.item()))
    return {"observed": [len(g) for g in ids], "setup_ms": setup_ms,
            "grad_max_abs": grad_diff, "weight_max_abs": weight_diff}


def sentinel(rank):
    """Every element differs by rank, parameter and offset; test SUM and mean."""
    count = 0
    for plan in layouts(C["n"]):
        group = 0
        for size in plan:
            tensors = [torch.arange(i % 4 + 1, dtype=torch.float32) + 17 * i
                       for i in range(group, group + size)]
            payload = torch.cat(tensors) + 4096 * rank
            dist.all_reduce(payload, op=dist.ReduceOp.SUM)
            for i, part in enumerate(payload.split([len(t) for t in tensors])):
                torch.testing.assert_close(part, tensors[i] * 2 + 4096, rtol=0, atol=0)
                torch.testing.assert_close(part / 2, tensors[i] + 2048, rtol=0, atol=0)
            group += size
            count += 1
        assert group == C["n"]
    return count


def service_benchmark(rank, dest):
    arrays = [torch.zeros(i * C["width"] ** 2) for i in range(1, C["n"] + 1)]
    rng = random.Random(2100)
    for sweep in range(-3, C["service_sweeps"]):
        sizes = list(range(1, C["n"] + 1))
        rng.shuffle(sizes)
        for size in sizes:
            p = arrays[size-1]
            dist.barrier()
            start = clock()
            dist.all_reduce(p)
            end = clock()
            put_line(dest, dict(kind="service", rank=rank, sweep=sweep, mib=size, start=start, end=end))


def jobs_for(stage, regime):
    if stage == "screen":
        selected = read_json("results/development.json")["hardware"][regime]["plans"]
        specs = {"default": "default", **{f"cap-{i}": i for i in C["cap_mib"]},
                 **{m: selected[m] for m in ("tail", "empirical_mean", "mean_model", "marginal", "same_k_mean")}}
        return specs
    return read_json("configs/frozen.json")["hardware"][regime]["specs"]


def worker(rank, port, stage, outdir):
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    # Rendezvous uses loopback. In 2.11 the stock Gloo factory constructs its
    # own device; this argument alone does not establish the data-plane route.
    opts = dist.ProcessGroupGloo._Options()
    opts._devices = [dist.ProcessGroupGloo.create_device(hostname="127.0.0.1")]
    store = dist.TCPStore("127.0.0.1", port, 2, rank == 0, TIMEOUT, use_libuv=False)
    dist.init_process_group("gloo", store=store, rank=rank, world_size=2, timeout=TIMEOUT, pg_options=opts)
    info = {}
    try:
        with gzip.open(outdir / f"{stage}-r{rank}.jsonl.gz", "wt", encoding="utf-8", compresslevel=2) as stream:
            if stage == "probe":
                info["sentinel_collectives"] = sentinel(rank)
                specs = {"default": "default", **{str(i): i for i in C["cap_mib"]},
                         "unequal": [2, 3, 1, 4]}
                for name, spec in specs.items():
                    info[name] = run_steps(rank, 1901, spec, "smooth", 2, name, stream,
                                           check_reference=name in ("default", "unequal"))
            elif stage == "calibration":
                service_benchmark(rank, stream)
                for regime in C["regimes"]:
                    info[regime] = run_steps(rank, C["hw_calibration_seed"], None, regime,
                                             C["hw_calibration_steps"], "unreduced", stream)
            else:
                dev = stage == "screen"
                frozen = {} if dev else read_json("configs/frozen.json")
                seeds = C["hw_dev_seeds"] if dev else frozen["hardware_test_seeds"]
                steps = C["hw_dev_steps_per_seed"] if dev else frozen["hardware_test_steps"]
                for seed in seeds:
                    jobs = []
                    for regime in C["regimes"]:
                        specs = jobs_for(stage, regime)
                        # Reuse an identical invocation, preserving separate runs for
                        # different native constructors even when they realize the same cuts.
                        seen = {}
                        for name, spec in specs.items():
                            key = tuple(spec) if isinstance(spec, list) else spec
                            if key not in seen:
                                seen[key] = name
                                jobs.append((regime, name, spec))
                            info[f"alias/{regime}/{name}"] = seen[key]
                    random.Random(seed + 77).shuffle(jobs)
                    for regime, name, spec in jobs:
                        info[f"{seed}/{regime}/{name}"] = run_steps(rank, seed, spec, regime, steps, name, stream)
                    stream.flush()
                    if rank == 0:
                        print(f"{stage} completed seed {seed}, {len(jobs)} conditions", flush=True)
        save_json(outdir / f"{stage}-r{rank}.json", info)
    finally:
        dist.destroy_process_group()


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("stage", choices=["probe", "calibration", "screen", "test"])
    p.add_argument("--out", default="data/hardware")
    args = p.parse_args()
    out = ROOT / args.out
    out.mkdir(exist_ok=True, parents=True)
    os.environ.update(OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", USE_LIBUV="0")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    start = time.perf_counter()
    mp.spawn(worker, args=(port, args.stage, out), nprocs=2, join=True)
    print(f"{args.stage} elapsed {time.perf_counter()-start:.3f} s", flush=True)
