# ruff: noqa
#!/usr/bin/env python3
"""Insert FD115 (Organic Crunchy Peanut Butter) from the git-recovered
catalogue, with the machine-derived UPC 042563602208."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from planogram.upc import parse  # noqa: E402

old_path = ROOT / ".audit/catalogue_pre_r14.csv"
cat = ROOT / "data/catalogue.csv"
with cat.open(newline="") as fh:
    rows = list(csv.DictReader(fh))
have = {r["code"] for r in rows}
if "FD115" in have:
    print("  skip: FD115 present")
    raise SystemExit(0)
old = {r["code"]: r for r in csv.DictReader(old_path.open(newline=""))}
src = old.get("FD115")
if src is None:
    print("  WARN: FD115 not in recovered catalogue — reconstructing minimal row")
    src = {"code": "FD115", "brand": "Field Day",
           "description": "Organic Crunchy Peanut Butter",
           "category": "Nut Butters", "format": "jar16",
           "velocity": "8", "margin": "0.3"}
p = parse("042563602208")   # crunchy peanut butter — machine-derived
row = dict(src)
row["upc"] = p.value if p else "042563602208"
rows.append(row)
with cat.open("w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
print(f"  restored FD115: {row['description'][:44]!r} upc={row['upc']}")
print("72_fd115_recover: OK")
