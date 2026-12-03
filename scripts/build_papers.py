"""Compile the two IEEE manuscripts and audit their figure/table/citation keys."""
import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "paper"
WANTED = {"eq:timeline","eq:selection","eq:wall","tab:performance","tab:paired","tab:overlap","tab:repeat","fig:factor"}


def build(lang):
    out = ROOT / "tmp/build" / lang
    out.mkdir(parents=True, exist_ok=True)
    cmd = ["tectonic","--keep-logs","--keep-intermediates","--outdir",str(out),lang+".tex"]
    env=dict(os.environ)
    # Freeze the TeX time at the UTC release date.
    env.setdefault("SOURCE_DATE_EPOCH","1796256000")
    proc = subprocess.run(cmd,cwd=PAPER,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,env=env)
    (ROOT / "logs" / f"typeset-{lang}.log").write_bytes(proc.stdout)
    if proc.returncode:
        raise RuntimeError(proc.stdout.decode("utf-8","replace")[-5000:])
    log = (out / (lang+".log")).read_text(encoding="utf-8",errors="replace")
    if re.search(r"undefined references|Citation .* undefined|Missing character:|LaTeX Error:",log):
        raise RuntimeError(f"Unresolved typesetting error, see {out}")
    aux = (out / (lang+".aux")).read_text(encoding="utf-8")
    labels = dict(re.findall(r"\\newlabel\{([^}]+)\}\{\{([^}]+)\}", aux))
    assert set(labels) == WANTED, labels
    cites = re.findall(r"\\citation\{([^}]+)\}",aux)
    references = re.findall(r"\\bibcite\{([^}]+)\}\{([^}]+)\}",aux)
    shutil.copyfile(out / (lang+".pdf"),PAPER / (lang+".pdf"))
    shutil.copyfile(out / (lang+".log"),ROOT / "logs" / f"latex-{lang}.log")
    return {"labels":labels,"cites":cites,"reference_numbers":references,
            "overfull":re.findall(r"Overfull \\[hv]box[^\n]*",log),
            "pdf_sha256":hashlib.sha256((PAPER / (lang+".pdf")).read_bytes()).hexdigest()}


def main():
    audits = {lang: build(lang) for lang in ("en","zh")}
    for name in ("labels","cites","reference_numbers"):
        assert audits["en"][name] == audits["zh"][name], (name,audits)
    (ROOT / "logs/paper-audit.json").write_text(json.dumps(audits,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(audits,ensure_ascii=False,indent=2))


if __name__ == "__main__":
    main()
