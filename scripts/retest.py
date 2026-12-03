"""Independently calculate the two real-hardware acquisitions from paired rank logs."""
import csv
import gzip
import json
import math
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
CFG = json.loads((ROOT / "configs/frozen.json").read_text(encoding="utf-8"))


def summary(folder):
    meta = [json.loads((folder / f"test-r{r}.json").read_text(encoding="utf-8")) for r in (0,1)]
    groups, losses = defaultdict(list), defaultdict(list)
    warm = 0
    with gzip.open(folder/"test-r0.jsonl.gz","rt",encoding="utf-8") as x, gzip.open(folder/"test-r1.jsonl.gz","rt",encoding="utf-8") as y:
        for line0,line1 in zip(x,y,strict=True):
            a,b = json.loads(line0),json.loads(line1)
            key = tuple(a[k] for k in ("regime","name","seed","i"))
            assert key == tuple(b[k] for k in ("regime","name","seed","i")) and [a["rank"],b["rank"]]==[0,1]
            regime,method,seed,step=key
            if step<0:
                warm+=1
                continue
            expected=CFG["hardware"][regime]["plans"][method]
            orders=[[entry[0] for entry in r["collective"]] for r in (a,b)]
            assert orders[0]==orders[1] and [len(ids) for ids in orders[0]]==expected
            assert sum(orders[0],[])==list(range(10))
            for r in (a,b):
                assert r["start"]<=r["backward"]<=min(r["ready"])<=max(r["ready"])<=r["reduced"]<=r["end"]
                for ids,issue,done in r["collective"]:
                    assert max(r["ready"][i] for i in ids)<=issue<=done<=r["reduced"]
            assert a["delay_ms"]==b["delay_ms"]
            window=(max(a["end"],b["end"])-min(a["start"],b["start"]))/1e6
            cells=groups[regime,method,seed]
            assert step==len(cells)
            cells.append(window)
            losses[regime,seed,step].append((a["loss"],b["loss"]))
    assert all(len(set(pairs))==1 for pairs in losses.values())
    out={}
    flat=[]
    n=len(CFG["hardware_test_seeds"])
    boot=np.random.default_rng(CFG["bootstrap_seed"]).integers(n,size=(CFG["bootstrap_replicates"],n))
    for regime,record in CFG["hardware"].items():
        matrices={}
        method_stats={}
        for name in record["specs"]:
            aliases=[m[f"alias/{regime}/{name}"] for m in meta]
            assert aliases[0]==aliases[1]
            rows=[]
            for seed in CFG["hardware_test_seeds"]:
                v=sorted(groups[regime,aliases[0],seed])
                assert len(v)==CFG["hardware_test_steps"]
                stats=(v[math.ceil(.95*len(v))-1],float(np.median(v)),float(np.mean(v)))
                rows.append(stats)
                flat.append([regime,name,seed,*stats])
            matrices[name]=np.array(rows)
            p95,p50,avg=matrices[name].mean(0)
            method_stats[name]=dict(p95_ms=float(p95),median_ms=float(p50),samples_s=float(64000/avg))
        def changes(ix):
            a=matrices["tail"][ix].mean(axis=-2)
            b=matrices[record["reference"]][ix].mean(axis=-2)
            return np.stack([a[...,0]-b[...,0],100*(a[...,0]/b[...,0]-1),
                             100*(a[...,1]/b[...,1]-1),100*(b[...,2]/a[...,2]-1)],axis=-1)
        estimates=changes(np.arange(n))
        lower,upper=np.quantile(changes(boot),[.025,.975],axis=0)
        deltas={k:[float(estimates[i]),float(lower[i]),float(upper[i])] for i,k in
                enumerate(["extra_p95_ms","p95_change_pct","median_change_pct","throughput_change_pct"])}
        out[regime]=dict(reference=record["reference"],methods=method_stats,joint_vs_reference=deltas)
    return dict(physical_steps=sum(map(len,groups.values())),warmup_steps=warm,regimes=out),flat


def main():
    original,_=summary(ROOT/"data/hardware")
    rerun,flat=summary(ROOT/"audit/rerun")
    evidence=json.loads((ROOT/"results/evidence.json").read_text(encoding="utf-8"))
    for regime,value in original["regimes"].items():
        ref=evidence["hardware/"+regime]
        np.testing.assert_allclose(value["methods"]["tail"]["p95_ms"],ref["candidate"]["p95_ms"],atol=1e-10,rtol=0)
        e,lo,hi=value["joint_vs_reference"]["p95_change_pct"]
        np.testing.assert_allclose([-e,-hi,-lo],ref["comparison"]["p95_saved_pct"],atol=1e-10,rtol=0)
    probes=[json.loads((ROOT / f"audit/rerun/probe-r{i}.json").read_text(encoding="utf-8")) for i in (0,1)]
    assert all(p["sentinel_collectives"]==2816 for p in probes)
    result={"original":original,"repeat":rerun,"probe":{"sentinel_calls_per_rank":2816,
            "max_grad_abs":max(p[k]["grad_max_abs"] for p in probes for k in ("default","unequal")),
            "max_weight_abs":max(p[k]["weight_max_abs"] for p in probes for k in ("default","unequal"))}}
    (ROOT/"audit/retest-results.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    with (ROOT/"audit/retest-blocks.csv").open("w",newline="",encoding="utf-8") as f:
        writer=csv.writer(f)
        writer.writerow(["regime","policy","seed","p95_ms","median_ms","mean_ms"])
        writer.writerows(flat)
    macros=[]
    for reg,tag in [("smooth","Low"),("bursty","Burst")]:
        r=rerun["regimes"][reg]
        vals={"Joint":r["methods"]["tail"]["p95_ms"],"Cap":r["methods"]["cap"]["p95_ms"]}
        for name,v in zip(["Change","Lo","Hi"],r["joint_vs_reference"]["p95_change_pct"],strict=True):
            vals[name]=v
        for k,v in vals.items():
            macros.append(rf"\newcommand{{\Repeat{tag}{k}}}{{{v:.2f}}}")
        print(reg,vals)
    (ROOT/"paper/generated/retest.tex").write_text("\n".join(macros)+"\n",encoding="utf-8")
    print("Physical steps",original["physical_steps"],rerun["physical_steps"])


if __name__=="__main__":
    main()
