"""Make shared IEEE table bodies, numeric macros, and a vector figure."""
import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from common import ROOT, read_json
from evaluate import METHODS

OUT = ROOT / "paper/generated"
NAMES = {"default": ("Default DDP","默认 DDP"), "cap": ("Tuned cap","调优固定桶"),
         "mean_model": ("Mean model","均值模型"), "empirical_mean": ("Empirical mean","逐轨迹均值"),
         "same_k_mean": ("Matched-$K$ mean","同桶数均值"), "marginal": ("Marginal p95","边际 p95"),
         "tail": ("Joint p95","联合 p95")}
GROUPS = [(d, r) for d in ("simulation","hardware") for r in ("smooth","bursty")]


def tr(en, zh):
    return rf"\tr{{{en}}}{{{zh}}}"


def rows(filename):
    with (ROOT / "results" / filename).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def save(filename, lines):
    (OUT / filename).write_text("\n".join(lines) + "\n", encoding="utf-8")


def interval(values, digits):
    v, lo, hi = values
    if v == lo == hi == 0:
        return r"$0\ [0,0]$"
    return "$" + rf"{v:.{digits}f}\ [{lo:.{digits}f},{hi:.{digits}f}]" + "$"


def main():
    OUT.mkdir(exist_ok=True)
    stats = {(r["domain"],r["regime"],r["method"]):r for r in rows("methods.csv")}
    evidence = read_json("results/evidence.json")
    costs = read_json("results/costs.json")
    dev = read_json("results/development.json")
    paired = {(r["domain"],r["regime"],r["baseline"]):r for r in rows("paired.csv")}
    labels = {"simulation": ("Replay","回放"), "hardware": ("Gloo","Gloo"),
              "smooth": ("low","低抖动"), "bursty": ("bursts","突发")}
    performance = []
    for method in METHODS:
        cells = [tr(*NAMES[method])]
        for d,r in GROUPS:
            s = stats[d,r,method]
            cells.extend([f'{float(s["p95_ms"]):.2f}', f'{float(s["median_ms"]):.2f}',
                          f'{float(s["samples_s"]):.0f}'])
        if method == "tail":
            cells = [rf"\textbf{{{c}}}" for c in cells]
        performance.append(" & ".join(cells) + r" \\")
    save("performance.tex", [r"\newcommand{\PerformanceRows}{%", *performance, "}"])
    primary = []
    overlap = []
    for d, r in GROUPS:
        ev = evidence[f"{d}/{r}"]
        ref = ev["reference"]
        label = tr(labels[d][0] + ", " + labels[r][0], labels[d][1] + "，" + labels[r][1])
        delta = ev["comparison"]
        cells = [label, tr(*NAMES[ref]), *[interval(delta[k], p) for k,p in (
            ("p95_saved_ms",2),("p95_saved_pct",2),("median_change_pct",2),("throughput_change_pct",2))]]
        primary.append(" & ".join(cells) + r" \\")
        if d == "hardware":
            for m in [ref, "tail"]:
                s = stats[d,r,m]
                group = tr(*labels[r])
                overlap.append(f'{group} & {s["sizes"].replace("/", "+")} & {float(s["exposed_p95_ms"]):.2f}'
                               f' & {float(s["overlap_mean_ms"]):.2f}' + r" \\")
    save("paired.tex", [r"\newcommand{\PairedRows}{%", *primary, "}"])
    save("overlap.tex", [r"\newcommand{\OverlapRows}{%", *overlap, "}"])
    plot = [r"\begin{tikzpicture}[x=.37cm,y=.51cm,font=\scriptsize]",
            r"\draw[gray!65,dashed] (0,-.45)--(0,3.45);",
            r"\draw[gray!80] (-6.4,-.65)--(6.35,-.65);"]
    for tick in [-6,-4,-2,0,2,4,6]:
        plot.append(rf"\draw ({tick},-.65)--({tick},-.76) node[below]{{{tick}}};")
    plot.append(r"\node[anchor=north] at (0,-1.18){\tr{p95 reduction (\%)}{p95 降幅（\%）}};")
    factor = {(r["ready"],r["service"],r["baseline"]):r for r in rows("mechanism.csv")}
    for j,(r,l) in enumerate([(a,b) for a in ("smooth","bursty") for b in ("smooth","bursty")]):
        y = 3-j
        lab = tr(labels[r][0]+" / "+labels[l][0], labels[r][1]+" / "+labels[l][1])
        plot.append(rf"\node[anchor=east,inner sep=1pt] at (-6.5,{y}) {{{lab}}};")
        for m, offset in [("mean_model",.14),("cap",-.14)]:
            p = factor[r,l,m]
            x,lo,hi = [float(p[k]) for k in ("saved_pct","lo95","hi95")]
            h = y + offset
            plot.append(rf"\draw[line width=.55pt] ({lo:.4f},{h})--({hi:.4f},{h});")
            for lim in (lo,hi):
                plot.append(rf"\draw ({lim:.4f},{h-.09:.3f})--({lim:.4f},{h+.09:.3f});")
            if m == "mean_model":
                plot.append(rf"\fill ({x:.4f},{h}) circle[radius=1.75pt];")
            else:
                plot.append(rf"\draw[fill=white] ({x-.13:.4f},{h-.10:.3f}) rectangle ({x+.13:.4f},{h+.10:.3f});")
    save("factor-plot.tex", [*plot, r"\end{tikzpicture}"])
    vals = {}
    for tag, d in [("Sim","simulation"),("Hw","hardware")]:
        item = evidence[f"{d}/bursty"]
        for key,k in [("Tail","candidate"),("Ref","reference_metrics")]:
            vals[tag+key] = f'{item[k]["p95_ms"]:.3f}' if d == "simulation" else f'{item[k]["p95_ms"]:.2f}'
        for key,value in zip(("Gain","Lo","Hi"),item["comparison"]["p95_saved_pct"],strict=True):
            vals[tag+key] = f"{value:.2f}"
    hw = evidence["hardware/bursty"]["comparison"]
    vals["HwSlow"],vals["HwSlowLo"],vals["HwSlowHi"] = (
        f"{-hw['p95_saved_pct'][i]:.2f}" for i in (0,2,1))
    vals["HwThroughLoss"] = f"{-hw['throughput_change_pct'][0]:.2f}"
    vals["SameK"] = f'{float(paired["simulation","bursty","same_k_mean"]["p95_saved_pct_estimate"]):.2f}'
    vals["MeanGain"] = f'{float(paired["simulation","bursty","mean_model"]["p95_saved_pct_estimate"]):.2f}'
    vals["ZeroP"] = f'{evidence["simulation/zero"]["candidate"]["p95_ms"]:.3f}'
    vals["SatP"] = f'{evidence["simulation/saturated"]["candidate"]["p95_ms"]:.3f}'
    vals["SetupMedian"] = f'{costs["setup_ms_rank0_median"]:.1f}'
    vals["ColdMax"] = f'{costs["setup_ms_rank0_max"]/1000:.2f}'
    vals["WarmTime"] = f'{costs["warmup_ms_per_condition_mean"]:.0f}'
    vals["PhysicalSteps"] = str(costs["timed_physical_steps"])
    vals["SearchTime"] = f'{1000*dev["hardware"]["bursty"]["search_seconds"]:.1f}'
    for tag,stage in [("CalTime","calibration"),("ScreenTime","screen"),("TestTime","test")]:
        msg = (ROOT / f"logs/hardware-{stage}.log").read_text(encoding="utf-8",errors="replace")
        vals[tag] = f'{float(re.search(r"elapsed ([0-9.]+) s",msg)[1]):.1f}'
    service = {r["mib"]:r for r in rows("gloo-service.csv")}
    vals["TenService"] = f'{float(service["10"]["median_ms"]):.1f}'
    vals["PayloadRate"] = f'{float(service["10"]["median_payload_GB_s"]):.3f}'
    save("values.tex", [rf"\newcommand{{\{k}}}{{{v}}}" for k,v in vals.items()])


if __name__ == "__main__":
    main()
