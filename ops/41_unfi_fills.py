# ruff: noqa
#!/usr/bin/env python3
"""Append the 28 SKU-matched provisions.coop barcodes as UPC fills."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from planogram.upc import parse  # noqa: E402

FILLS = [
    ("NFR001", "043182008563"), ("NFR004", "043182008570"),
    ("NFR007", "043182008945"), ("NFR011", "043182008921"),
    ("NFR014", "043182008686"), ("NFR015", "043182008693"),
    ("NFR017", "043182008518"), ("NFR018", "043182008914"),
    ("PCF029", "023547300211"), ("PCF030", "023547300013"),
    ("BRM118", "039978039026"),
    ("PAT001", "810981022379"), ("PAT003", "810981022294"),
    ("PAT005", "810981022126"), ("PAT006", "810981022119"),
    ("PAT009", "810981021907"), ("PAT012", "810981021150"),
    ("FD029", "042563606459"), ("FD030", "042563606466"),
    ("FD031", "042563606473"), ("FD173", "042563604813"),
    ("FD175", "042563604943"), ("FD182", "042563604875"),
    ("FD184", "042563604950"), ("FD187", "042563604905"),
    ("FD188", "042563604868"), ("FD199", "042563604820"),
]

dispo = ROOT / "data/disposition.csv"
with dispo.open(newline="") as fh:
    existing = list(csv.DictReader(fh))
have = {(r["code"], r["action"]) for r in existing}
added = []
for code, raw in FILLS:
    if (code, "upc") in have:
        continue
    p = parse(raw)
    if not p:
        print(f"  WARN: {code} {raw} failed parse — skipped")
        continue
    added.append({"code": code, "action": "upc", "new_brand": "",
                  "new_category": "", "new_upc": p.value,
                  "reason": "provisions.coop Shopify barcode, SKU==UNFI number",
                  "source": f"citymarket.provisions.coop UNFI record {raw}"})
if not added:
    print("  skip: none new")
    sys.exit(0)
with dispo.open("a", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(existing[0].keys()),
                       lineterminator="\n")
    w.writerows(added)
print(f"  appended {len(added)} fills")
