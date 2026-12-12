# ruff: noqa
#!/usr/bin/env python3
"""Group products by barcode and decide which shared barcodes are real duplicates.

Sharing a barcode means one of two things: the same product entered twice, or two
products with a placeholder barcode. Only the first is safe to drop, so each group
is scored on description similarity and ambiguous groups are left alone.

Dry run by default, --go drops the duplicate. The kept row is the one that names
its size, then the lowest code.
"""

from __future__ import annotations

import re
import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

from planogram.upc import parse

ROOT = Path(__file__).resolve().parent.parent
GO = "--go" in sys.argv
ZEROES = {"0" * 11, "0" * 12}
NOISE = re.compile(r"\b(\d+(\.\d+)?\s*(oz|lb|lbs|fl|ct|pack)|woodstock|organic|the)\b")
SIZE = re.compile(r"\d+(\.\d+)?\s*(oz|lb|lbs|fl|ct)")


def tokens(text: str) -> set[str]:
    cleaned = NOISE.sub(" ", (text or "").lower())
    return {t for t in re.split(r"[^a-z]+", cleaned) if len(t) > 2}


def similarity(a: str, b: str) -> float:
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def main() -> int:
    db = sqlite3.connect(ROOT / "planogram.db")
    rows = db.execute("select id, code, upc, description from product").fetchall()
    groups: dict[str, list[tuple[int, str, str]]] = defaultdict(list)
    for pid, code, raw, desc in rows:
        value = (raw or "").strip()
        if not value or value in ZEROES:
            continue
        parsed = parse(value)
        if parsed is None:
            continue
        groups[parsed.value].append((pid, code, desc or ""))

    same, different, unclear = [], [], []
    for value, members in groups.items():
        if len(members) < 2:
            continue
        scores = [
            similarity(a[2], b[2])
            for i, a in enumerate(members) for b in members[i + 1:]
        ]
        worst = min(scores)
        (same if worst >= 0.8 else different if worst <= 0.4 else unclear).append(
            (value, members, worst))

    for title, bucket in (("SAME PRODUCT - safe to drop", same),
                          ("DIFFERENT PRODUCTS - keep both", different),
                          ("AMBIGUOUS - left alone", unclear)):
        print(f"\n{title}: {len(bucket)}")
        for value, members, worst in bucket[:200]:
            codes = " ".join(m[1] for m in members)
            print(f"  {value} worst={worst:.2f}  {codes}")
            for _pid, code, desc in members:
                print(f"      {code:8} {desc[:60]}")

    if GO:
        dropped = 0
        for _value, members, _worst in same:
            ordered = sorted(members, key=lambda m: (not SIZE.search(m[2]), m[1]))
            for pid, _code, _desc in ordered[1:]:
                db.execute("delete from placement where product_id=?", (pid,))
                db.execute("delete from product where id=?", (pid,))
                dropped += 1
        db.commit()
        print(f"\ndropped {dropped}")
    else:
        print("\ndry run - rerun with --go")
    return 0


if __name__ == "__main__":
    sys.exit(main())
