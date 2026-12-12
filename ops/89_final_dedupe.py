# ruff: noqa
#!/usr/bin/env python3
"""Final Field Day consolidation: FD66 mismatch fix + 6 same-product dedupes."""
from __future__ import annotations

import csv
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GO = "--go" in sys.argv

FIXES = {"FD66": "042563600655"}   # mini twist, not skinny stick
DEDUPES = [   # (keep, drop) — verified same product
    ("FD56", "FD267"), ("FD162", "FD243"), ("FD163", "FD194"),
    ("FD076", "FD122"), ("FD031", "FD161"), ("FD046", "FD107"),
    ("FD052", "FD109"),
]

dispo = ROOT / "data/disposition.csv"
with dispo.open(newline="") as fh:
    existing = list(csv.DictReader(fh))
have = {(r["code"], r["action"]) for r in existing}


def add(code, action, new_upc="", reason="", source=""):
    if (code, action) in have:
        return
    existing.append({"code": code, "action": action, "new_brand": "",
                     "new_category": "", "new_upc": new_upc,
                     "reason": reason, "source": source})
    have.add((code, action))


for code, upc in FIXES.items():
    add(code, "upc", upc, "mini twist, not skinny stick — sitemap slug",
        "fielddayproducts.com")
for keep, drop in DEDUPES:
    add(drop, "remove", "", "same product as " + keep, "verified pair")

with dispo.open("w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(existing[0].keys()),
                       lineterminator="\n")
    w.writeheader()
    w.writerows(existing)
print(f"dispositions: {len(existing)} rows ({1 + len(DEDUPES)} new)")
