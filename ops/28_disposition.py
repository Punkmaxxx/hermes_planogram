# ruff: noqa
#!/usr/bin/env python3
"""Disposition pass: applies data/disposition.csv (rebrand/remove/fill).
Dry-run by default; --go writes catalogue.csv (backup first)."""
from __future__ import annotations

import csv
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GO = "--go" in sys.argv
DISPO = ROOT / "data/disposition.csv"

DISPOSITIONS = [
    {"code": "HUM007", "action": "rebrand", "new_brand": "Humble Brands",
     "new_category": "Personal Care", "new_upc": "",
     "reason": "Humble Brands Mountain Lavender deodorant 2.5oz; "
               "humblebrands.com + Walmart + Target listings",
     "source": "https://humblebrands.com/products/mountain-lavender-natural-deodorant"},
    {"code": "PCF001", "action": "rebrand", "new_brand": "Everyone",
     "new_category": "Household", "new_upc": "",
     "reason": "Everyone Hand Soap Pacific Eucalyptus is EO Products' brand",
     "source": "https://www.eoproducts.com/products/everyone-pacific-eucalyptus-hand-soap"},
    {"code": "PCF032", "action": "rebrand", "new_brand": "Everyone",
     "new_category": "Household", "new_upc": "",
     "reason": "Everyone Pacific Eucalyptus 3in1 Soap is EO Products' brand",
     "source": "https://www.eoproducts.com/products/pacific-eucalyptus-3in1-soap"},
    {"code": "PCF002", "action": "rebrand+upc", "new_brand": "Every Man Jack",
     "new_category": "Household", "new_upc": "878639013667",
     "reason": "Every Man Jack Cold Plunge Pacific Dive 5oz bar soap; "
               "check-digit valid; two retail listings agree",
     "source": "https://www.herbspro.com/products/pacific-dive-bar-soap-288086"},
    {"code": "PCF025", "action": "rebrand", "new_brand": "Emerald Cove",
     "new_category": "Grocery", "new_upc": "",
     "reason": "Emerald Cove is Great Eastern Sun's seaweed brand",
     "source": "https://great-eastern-sun.com/collections/emerald-cove"},
    {"code": "PCF029", "action": "rebrand", "new_brand": "Emerald Cove",
     "new_category": "Grocery", "new_upc": "",
     "reason": "Emerald Cove Pacific Kombu", "source": "see PCF025"},
    {"code": "PCF030", "action": "rebrand", "new_brand": "Emerald Cove",
     "new_category": "Grocery", "new_upc": "",
     "reason": "Emerald Cove Pacific Wakame", "source": "see PCF025"},
]

if not DISPO.exists():
    with DISPO.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["code", "action", "new_brand",
                                           "new_category", "new_upc",
                                           "reason", "source"],
                           lineterminator="\n")
        w.writeheader()
        w.writerows(DISPOSITIONS)
    print(f"wrote {DISPO} with {len(DISPOSITIONS)} verified dispositions")

by_code = {r["code"]: r for r in csv.DictReader(DISPO.open(newline=""))}
cat = ROOT / "data/catalogue.csv"
rows = list(csv.DictReader(cat.open(newline="")))
fields = list(rows[0].keys())

applied, missing = 0, []
out = []
for r in rows:
    d = by_code.get(r["code"])
    if not d:
        out.append(r)
        continue
    if d["action"].startswith("remove"):
        print(f"  REMOVE {r['code']} — {d['reason']}")
        applied += 1
        continue
    new = dict(r)
    if d["new_brand"]:
        new["brand"] = d["new_brand"]
    if d["new_category"]:
        new["category"] = d["new_category"]
    if d["new_upc"]:
        new["upc"] = d["new_upc"]
    if d["action"] == "blank_upc":
        new["upc"] = ""
    changed = [k for k in fields if new[k] != r[k]]
    if changed:
        print(f"  {d['action']:12} {r['code']}: "
              + ", ".join(f"{k} -> {new[k]!r}" for k in changed))
        applied += 1
    out.append(new)

for code in by_code:
    if code not in {r["code"] for r in rows}:
        missing.append(code)
if missing:
    print(f"  WARN: disposition codes not in catalogue: {missing}")

print(f"\ncatalogue {len(rows)} rows; {applied} dispositions to apply")
if not applied:
    sys.exit(0)
if not GO:
    print("DRY RUN — re-run with --go (backup .pre-dispo is made)")
    sys.exit(0)
shutil.copy(cat, cat.with_suffix(".csv.pre-dispo"))
with cat.open("w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    w.writerows(out)
print(f"wrote {cat.name}")
