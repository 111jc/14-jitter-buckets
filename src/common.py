"""Shared configuration, compressed records and serialization."""
import gzip
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESIGN = json.loads((ROOT / "configs/design.json").read_text(encoding="utf-8"))


def read_json(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def save_json(path, value):
    dest = ROOT / path
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def records(path):
    with gzip.open(ROOT / path, "rt", encoding="utf-8") as stream:
        for line in stream:
            yield json.loads(line)


def put_line(stream, value):
    stream.write(json.dumps(value, separators=(",", ":")) + "\n")
