# ruff: noqa
#!/usr/bin/env python3
"""Fix Field Day/Cascadian category+format misassignments; append placeholder
blanks (corrected range rule). Dry-run by default; --go writes catalogue.csv."""
from __future__ import annotations

import csv
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GO = "--go" in sys.argv
CAT = ROOT / "data/catalogue.csv"

CATEGORY_RULES = [  # first keyword match wins (lowercased description)
    ("shampoo", "Personal Care"), ("conditioner", "Personal Care"),
    ("hand soap", "Personal Care"),
    ("dish", "Household"), ("laundry", "Household"),
    ("cleaner", "Household"), ("trash", "Household"),
    ("pizza sauce", "Pasta Sauce"), ("pasta sauce", "Pasta Sauce"),
    ("marinara", "Pasta Sauce"), ("arrabbiata", "Pasta Sauce"),
    ("panko", "Baking"), ("bread crumbs", "Baking"),
    ("broth", "Soups"), ("stock", "Soups"), ("soup", "Soups"),
    ("sandwich creme", "Cookies"),
    ("sparkling", "Beverages"), ("cola", "Beverages"),
    ("pasta", "Pasta"), ("mac &", "Pasta"),
    ("cookie", "Cookies"),
    ("chips", "Snacks"), ("pita", "Snacks"),
]
FORMAT_RULES = {  # keyword -> confident format override (Field Day only)
    "shampoo": "bottle12", "conditioner": "bottle12", "hand soap": "bottle12",
    "cola": "can12std", "root beer": "can12std",
    "cherry vanilla": "can12std", "sandwich creme": "boxCookie",
}
CAS_FORMAT = [  # (keyword, format) — Cascadian frozen/cereal rows
    ("riced cauliflower", "fveg"), ("corn", "fveg"),
    ("mango", "fbag"), ("blackberries", "fbag"), ("cherry berry", "fbag"),
    ("harvest berries", "cereal10"), ("puffs", "cereal10"),
    ("fruitful o", "cereal10"), ("oats and honey", "cereal10"),
]

rows = list(csv.DictReader(CAT.open(newline="")))
fields = list(rows[0].keys())
changes: list[tuple[str, str]] = []
out = []
for r in rows:
    new = dict(r)
    d = r["description"].lower()
    if r["brand"] == "Field Day" and r["category"] == "Canned Goods":
        for kw, cat in CATEGORY_RULES:
            if kw in d:
                new["category"] = cat
                if kw in FORMAT_RULES:
                    new["format"] = FORMAT_RULES[kw]
                break
    if r["brand"] == "Cascadian Farm" and r["category"] == "Beverages":
        new["category"] = "Frozen"
        for kw, fmt in CAS_FORMAT:
            if kw in d:
                new["format"] = fmt
                break
    diffs = [k for k in fields if new[k] != r[k]]
    for k in diffs:
        changes.append((r["code"],
                        f"{k}: {r[k]!r} -> {new[k]!r}"))
    out.append(new)

print(f"catalogue rows: {len(rows)}; category/format changes: {len(changes)}")
for code, what in changes:
    print(f"  {code:8} {what}")
if not changes:
    print("nothing to do")
    sys.exit(0)
if not GO:
    print("\nDRY RUN — re-run with --go (backup .pre-catfmt is made)")
    sys.exit(0)
shutil.copy(CAT, CAT.with_suffix(".csv.pre-catfmt"))
with CAT.open("w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    w.writerows(out)
print(f"wrote {CAT.name}")
