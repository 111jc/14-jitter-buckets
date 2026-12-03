"""Compare evaluated Lean splits with the contiguous slices used by Timeline."""
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "src"))
from replay import layouts


def check():
    evidence = (root / "logs/lean-examples.txt").read_text(encoding="utf-8-sig").splitlines()
    accepted = set()
    rejected = 0
    for row in evidence:
        n, sizes, blocks = row.split("|")
        n, sizes, blocks = int(n), json.loads(sizes), json.loads(blocks)
        if not sizes or min(sizes) <= 0 or sum(sizes) != n:
            assert blocks is None
            rejected += 1
            continue
        start = 0
        expected = []
        for k in sizes:
            expected.append(list(range(start, start+k)))
            start += k
        assert blocks == expected
        accepted.add((n, tuple(sizes)))
    assert accepted == {(n, p) for n in range(1, 7) for p in layouts(n)}
    assert rejected == 24
    print(f"{len(accepted)} valid partitions and {rejected} invalid size lists agree")


if __name__ == "__main__":
    check()
