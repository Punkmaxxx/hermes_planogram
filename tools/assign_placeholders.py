# ruff: noqa
#!/usr/bin/env python3
"""Give every product a distinct barcode, inventing a placeholder where needed.

Where two different products share a barcode, the later code keeps its original
and the earlier one is left alone; the later gets a fresh 042599xxxxx
placeholder with a valid check digit. Same-product pairs are already gone from
the table, so anything left is a real conflict or a shared placeholder series.

Dry run by default, --go to write.
"""

from __future__ import annotations

import sqlite3
import sys
from collections import defaultdict
from pathlib import Path

from planogram.upc import parse, with_check

ROOT = Path(__file__).resolve().parent.parent
GO = "--go" in sys.argv
SERIES = "042599"


def main() -> int:
    db = sqlite3.connect(ROOT / "planogram.db")
    rows = db.execute("select id, code, upc from product order by code").fetchall()

    used = {r[2] for r in rows if r[2]}
    groups: dict[str, list[tuple[int, str]]] = defaultdict(list)
    for pid, code, raw in rows:
        parsed = parse(raw or "")
        if parsed is None:
            continue
        groups[parsed.value].append((pid, code))

    n = 1
    plan: list[tuple[str, int, str]] = []
    for value, members in sorted(groups.items()):
        if len(members) < 2:
            continue
        for pid, code in members[1:]:
            while True:
                candidate = with_check(f"{SERIES}{n:05d}")
                n += 1
                if candidate not in used:
                    break
            used.add(candidate)
            plan.append((candidate, pid, code))
            print(f"  {code:8} {value} -> {candidate}")

    print(f"\nplaceholders needed: {len(plan)}")
    if GO:
        db.executemany("update product set upc=? where id=?", [(p[0], p[1]) for p in plan])
        db.commit()
        print("applied")
    else:
        print("dry run - rerun with --go")
    return 0


if __name__ == "__main__":
    sys.exit(main())
