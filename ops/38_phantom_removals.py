# ruff: noqa
#!/usr/bin/env python3
"""Removals (sitemap category stubs scraped as products) + PCF069 fix.
Appends to disposition.csv; the apply pass + prune clears DB rows."""
from __future__ import annotations

import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from planogram.upc import parse  # noqa: E402

NEW = [
    {"code": c, "action": "remove", "new_brand": "", "new_category": "",
     "new_upc": "",
     "reason": "sitemap category title scraped as a product (not a SKU)",
     "source": "arrowheadmills.com category page"}
    for c in ("AHM033", "AHM034", "AHM035", "AHM036", "AHM037")
] + [
    {"code": "PCF069", "action": "rebrand+upc", "new_brand": "Unbranded",
     "new_category": "Produce", "new_upc": parse("855139005194").value,
     "reason": "real pre-packaged produce item; UPC verified by "
               "nutritionvalue.org + EWG + OFF; 'Pacific Foods' mis-brand",
     "source": "https://www.ewg.org/foodscores/products/"
               "855139005194-NotaBrandedItemFreshAsparagusHandSelectedTrimmed/"},
]

dispo = ROOT / "data/disposition.csv"
with dispo.open(newline="") as fh:
    existing = list(csv.DictReader(fh))
have = {(r["code"], r["action"]) for r in existing}
added = [e for e in NEW if (e["code"], e["action"]) not in have]
if not added:
    print("  skip: no new dispositions")
    sys.exit(0)
fields = list(existing[0].keys())
with dispo.open("a", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
    w.writerows(added)
print(f"  appended {len(added)}: 5 phantom removals + PCF069 fix")
