# ruff: noqa
#!/usr/bin/env python3
"""Rewrite stored UPCs to canonical UPC-A/EAN-13, or to empty.

The all-zeros sentinel and a missing check digit are both fixed here. Unusable
values are reported and left alone. Dry run by default, --go to write.
"""

from __future__ import annotations

import sqlite3
import sys
from collections import Counter
from pathlib import Path

from planogram.upc import parse

ROOT = Path(__file__).resolve().parent.parent
GO = "--go" in sys.argv
ZEROES = {"0" * 11, "0" * 12}


def main() -> int:
    db = sqlite3.connect(ROOT / "planogram.db")
    rows = db.execute("select id, code, upc from product").fetchall()
    counts: Counter[str] = Counter()
    examples: dict[str, list[str]] = {}
    changes: list[tuple[str, int]] = []

    for pid, code, raw in rows:
        value = (raw or "").strip()
        if value in ZEROES:
            counts["sentinel"] += 1
            changes.append(("", pid))
            continue
        if not value:
            counts["empty"] += 1
            continue
        parsed = parse(value)
        if parsed is None:
            counts["unusable"] += 1
            examples.setdefault("unusable", []).append(f"{code} {value!r}")
            continue
        if parsed.value == value:
            counts["ok"] += 1
            continue
        kind = "corrected" if parsed.corrected else "check_added"
        if parsed.indicator:
            kind = "indicator"
        counts[kind] += 1
        examples.setdefault(kind, []).append(f"{code} {value} -> {parsed.value}")
        changes.append((parsed.value, pid))

    print("  ".join(f"{k}={v}" for k, v in sorted(counts.items())))
    for kind, lines in examples.items():
        print(f"\n{kind}:")
        for line in lines[:15]:
            print(f"  {line}")

    if GO:
        db.executemany("update product set upc=? where id=?", changes)
        db.commit()
        print(f"\napplied {len(changes)}")
    else:
        print(f"\nwould change {len(changes)} - rerun with --go")
    return 0


if __name__ == "__main__":
    sys.exit(main())
