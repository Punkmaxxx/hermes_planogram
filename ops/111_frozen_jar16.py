#!/usr/bin/env python3
"""ops/111 - frozen 16 oz blends are not in jars.

jar16 is a shelf-stable glass jar; the frozen broccoli/cauliflower blends were
imported onto it. fveg16 is the frozen-vegetable 16 oz preset. Only rows in
category Frozen are touched, and every change is printed.
"""
from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CAT = ROOT / "data" / "catalogue.csv"


def main() -> None:
    rows = list(csv.DictReader(CAT.open(newline="")))
    fields = list(rows[0].keys())
    hits = [r for r in rows if r["category"] == "Frozen" and r["format"] == "jar16"]
    if not hits:
        print("  no Frozen jar16 rows (skip)")
    for r in hits:
        r["format"] = "fveg16"
        print(f"  {r['code']}: jar16 -> fveg16  ({r['description']})")
    if hits:
        with CAT.open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)
        print(f"  rewrote {CAT.name}: {len(hits)} rows")
    print("111_frozen_jar16: OK")


if __name__ == "__main__":
    main()
