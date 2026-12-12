# ruff: noqa
#!/usr/bin/env python3
"""Append the three retail-verified UPC fills to data/disposition.csv."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from planogram.upc import parse  # noqa: E402

FILLS = [
    ("KET050", "708163118531",
     "Boulder Canyon Olive Oil Kettle Chips Classic Sea Salt (base SKU); "
     "Sprouts/Vitacost/allergeninside agree"),
    ("PCF032", "636874231327",
     "Everyone 3-in-1 Pacific Eucalyptus 32oz; Harmons + PureModernLiving agree"),
    ("HUM007", "858514006014",
     "Humble Brands Mountain Lavender original 2.5oz; iHerb/MyOTCStore/VitaNet agree"),
]

dispo = ROOT / "data/disposition.csv"
with dispo.open(newline="") as fh:
    existing = list(csv.DictReader(fh))
have = {(r["code"], r["action"]) for r in existing}
added = []
for code, raw, why in FILLS:
    if (code, "upc") in have:
        continue
    p = parse(raw)
    if not p:
        print(f"  WARN: {code} {raw} failed parse - skipped")
        continue
    added.append({"code": code, "action": "upc", "new_brand": "",
                  "new_category": "", "new_upc": p.value, "reason": why,
                  "source": f"retail-verified {raw}"})
if not added:
    print("  skip: none new")
    sys.exit(0)
with dispo.open("a", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(existing[0].keys()),
                       lineterminator="\n")
    w.writerows(added)
print(f"  appended {len(added)} fills")
