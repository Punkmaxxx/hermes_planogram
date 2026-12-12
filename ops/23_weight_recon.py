# ruff: noqa
#!/usr/bin/env python3
"""Weight reconciliation: label size in description vs DB (post-sync) vs
formats.csv vs pre-sync backup (planogram.db.pre-upc). Read-only."""
from __future__ import annotations

import csv
import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
G = {"oz": 28.3495, "lb": 453.592, "g": 1.0, "kg": 1000.0}
LABEL = re.compile(r"(\d+(?:\.\d+)?)\s*(oz|lb|g|kg)\b", re.I)
LIQUID = re.compile(r"fl oz|fluid|ml\b|\bl\b|liter", re.I)

fmt_w: dict[str, float] = {}
with (ROOT / "data/formats.csv").open(newline="") as fh:
    for row in csv.DictReader(fh):
        fmt_w[row["code"]] = float(row["weight_g"])

cur = sqlite3.connect(ROOT / "planogram.db")
cur.row_factory = sqlite3.Row
pre_path = ROOT / "planogram.db.pre-upc"
pre = sqlite3.connect(pre_path) if pre_path.exists() else None
pre_dims: dict[str, tuple[int, int, int, int]] = {}
if pre:
    pre.row_factory = sqlite3.Row
    for r in pre.execute("SELECT code, width_mm, height_mm, depth_mm, weight_g"
                         " FROM product"):
        pre_dims[r["code"]] = (r["width_mm"], r["height_mm"],
                               r["depth_mm"], r["weight_g"])

rows = {r["code"]: dict(r) for r in cur.execute(
    "SELECT code, description, width_mm, height_mm, depth_mm, weight_g, format"
    " FROM product")}

stats = {"label_db": 0, "label_fmt": 0, "both": 0, "neither": 0,
         "no_label": 0, "no_pre": 0}
samples: dict[str, list[str]] = {"label_db": [], "label_fmt": [],
                                 "both": [], "neither": []}
delta_pre_vs_fmt = 0

for code, r in rows.items():
    desc = r["description"] or ""
    if LIQUID.search(desc):
        stats["no_label"] += 1
        continue
    m = LABEL.search(desc)
    if not m:
        stats["no_label"] += 1
        continue
    qty, unit = float(m.group(1)), m.group(2).lower()
    label_g = qty * G[unit]
    fmt_g = fmt_w.get(r["format"], 0)
    pre_g = pre_dims.get(code, (0, 0, 0, 0))[3]
    if pre_g and pre_g != r["weight_g"]:
        delta_pre_vs_fmt += 1
    if not fmt_g:
        stats["no_label"] += 1
        continue
    tol = max(0.12 * label_g, 6.0)
    db_ok = abs(r["weight_g"] - label_g) <= tol
    fmt_ok = abs(fmt_g - label_g) <= tol
    if db_ok and fmt_ok:
        stats["both"] += 1
    elif db_ok:
        stats["label_db"] += 1
    elif fmt_ok:
        stats["label_fmt"] += 1
    else:
        stats["neither"] += 1
    key = ("both" if db_ok and fmt_ok else
           "label_db" if db_ok else "label_fmt" if fmt_ok else "neither")
    if len(samples[key]) < 25:
        samples[key].append(
            f"{code} {desc[:42]!r} label={label_g:.0f}g db={r['weight_g']}"
            f" fmt={fmt_g:.0f} pre={pre_g}")

print(f"products: {len(rows)}   pre-upc backup: {'yes' if pre else 'MISSING'}")
print(f"rows where backup weight differs from current (sync victims): "
      f"{delta_pre_vs_fmt}")
print("\n== label agreement (solid sizes only) ==")
for k, v in stats.items():
    print(f"  {k}: {v}")
for k in ("label_db", "label_fmt", "both", "neither"):
    print(f"\n-- {k} samples --")
    for s in samples[k]:
        print(f"  {s}")
print("\n(read-only; nothing was written)")
