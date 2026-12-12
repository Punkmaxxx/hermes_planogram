# ruff: noqa
#!/usr/bin/env python3
"""Restore scraped/normalized dims from planogram.db.pre-upc; also strip dims
from sync_catalogue.py permanently. Dry-run by default; --go writes."""
from __future__ import annotations

import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GO = "--go" in sys.argv


def load(rel: str) -> str:
    return (ROOT / rel).read_text()


def save(rel: str, text: str) -> None:
    (ROOT / rel).write_text(text)


print("== sync tool: dims are out of bounds ==")
t = load("tools/sync_catalogue.py")
if "dims are out of bounds" in t:
    print("  skip (already applied): sync dims ban")
else:
    t = t.replace(
        '    dims = fmt.get(r["format"])\n'
        "    if dims is None:\n"
        '        print(f"SKIP {code}: unknown format {r[\'format\']!r}")\n'
        "        continue\n"
        "    w, h, d, wt = dims\n",
        '    if r["format"] not in fmt:\n'
        '        print(f"SKIP {code}: unknown format {r[\'format\']!r}")\n'
        "        continue\n", 1)
    t = t.replace(
        '            "category": r["category"], "format": r["format"],\n'
        '            "width_mm": w, "height_mm": h, "depth_mm": d, "weight_g": wt,\n',
        '            "category": r["category"], "format": r["format"],\n'
        "            # dims are measured data managed outside the sync\n", 1)
    t = t.replace(
        '    want = {"upc": r["upc"].strip(), "brand": r["brand"],'
        ' "description": r["description"],\n',
        '    want = {"upc": r["upc"].strip(), "brand": r["brand"],'
        ' "description": r["description"],\n', 1)
    save("tools/sync_catalogue.py", t)
    print("  applied: sync no longer writes dims (verify with a dry-run below)")

print("== restore dims from pre-upc backup ==")
cur = sqlite3.connect(ROOT / "planogram.db")
cur.row_factory = sqlite3.Row
pre = sqlite3.connect(ROOT / "planogram.db.pre-upc")
pre.row_factory = sqlite3.Row
backup = {r["code"]: (r["width_mm"], r["height_mm"], r["depth_mm"], r["weight_g"])
          for r in pre.execute(
              "SELECT code, width_mm, height_mm, depth_mm, weight_g FROM product")}
changes: list[tuple[str, dict[str, tuple[int, int]]]] = []
missing = 0
for r in cur.execute("SELECT code, id, width_mm, height_mm, depth_mm, weight_g"
                     " FROM product"):
    b = backup.get(r["code"])
    if b is None:
        missing += 1
        continue
    diff = {}
    for key, new in zip(("width_mm", "height_mm", "depth_mm", "weight_g"), b, strict=False):
        old = r[key]
        if old != new:
            diff[key] = (old, new)
    if diff:
        changes.append((r["code"], diff))

per_dim = {k: 0 for k in ("width_mm", "height_mm", "depth_mm", "weight_g")}
for _c, diff in changes:
    for k in diff:
        per_dim[k] += 1
print(f"rows to restore: {len(changes)}  (products missing from backup: {missing})")
print(f"per-dimension changes: {per_dim}")
for code, diff in changes[:30]:
    pretty = ", ".join(f"{k} {o}->{n}" for k, (o, n) in diff.items())
    print(f"  {code:8} {pretty}")
if not changes:
    print("nothing to restore")
    sys.exit(0)
if not GO:
    print("\nDRY RUN — re-run with --go to restore")
    sys.exit(0)
for code, diff in changes:
    sets = ",".join(f"{k} = ?" for k in diff)
    vals = [n for _o, n in diff.values()]
    cur.execute(f"UPDATE product SET {sets} WHERE code = ?", (*vals, code))
cur.commit()
print(f"restored {len(changes)} rows from planogram.db.pre-upc")
