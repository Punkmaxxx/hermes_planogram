# ruff: noqa
#!/usr/bin/env python3
"""Deep audit: fabricated placeholders (leading-zero-aware rule), Field Day
and Cascadian category/format mismatches, mis-brand suspects. Read-only."""
from __future__ import annotations

import csv
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
rows = list(csv.DictReader((ROOT / "data/catalogue.csv").open(newline="")))

print(f"== 1. fabricated placeholder range (rule fixed: strip leading zeros) ==")
hits = []
for r in rows:
    v = (r["upc"] or "").strip()
    n = int(v) if v.isdigit() else 0
    if 4259000000 <= n <= 4259999999 or 4259900000 <= n <= 4259999999:
        hits.append(r)
print(f"  {len(hits)} fabricated rows")
for r in hits:
    print(f"  {r['code']:8} {r['upc']:14} {r['brand'][:16]:16} {r['description'][:44]}")

print("\n== 2. Field Day rows filed as Canned Goods whose description disagrees ==")
MAP = {
    "shampoo": "Personal Care", "conditioner": "Personal Care",
    "hand soap": "Personal Care", "dish": "Household",
    "laundry": "Household", "cleaner": "Household",
    "trash": "Household", "towel": "Household", "tissue": "Household",
    "napkin": "Household", "foil": "Household",
    "chips": "Snacks", "pita": "Snacks", "pretzel": "Snacks",
    "soda": "Beverages", "sparkling": "Beverages",
    "pasta": "Pasta", "spaghetti": "Pasta", "penne": "Pasta",
    "fusilli": "Pasta", "linguine": "Pasta", "mac &": "Pasta",
    "sauce": "Pasta Sauce", "marinara": "Pasta Sauce", "salsa": "Salsa",
    "cookie": "Cookies", "creme": "Cookies",
    "cracker": "Crackers", "cereal": "Cereal", "oatmeal": "Cereal",
    "panko": "Baking", "bread crumbs": "Baking", "broth": "Soups",
    "stock": "Soups", "soup": "Soups", "almond butter": "Nut Butters",
}
bad = []
for r in rows:
    if r["brand"] != "Field Day" or r["category"] != "Canned Goods":
        continue
    d = r["description"].lower()
    for kw, expected in MAP.items():
        if kw in d and expected != "Canned Goods":
            bad.append((r["code"], expected, r["format"], r["description"][:40]))
            break
print(f"  {len(bad)} mismatches")
by_expected = Counter(e for _c, e, _f, _d in bad)
print(f"  expected-category census: {dict(by_expected)}")
for code, expected, fmt, desc in bad[:45]:
    print(f"  {code:8} -> {expected:14} (now: Canned Goods/{fmt}) {desc!r}")

print("\n== 3. Cascadian rows filed as Beverages / can12std ==")
cas = [r for r in rows if r["brand"] == "Cascadian Farm"
       and (r["category"] == "Beverages" or r["format"] == "can12std")]
print(f"  {len(cas)} rows")
for r in cas:
    print(f"  {r['code']:8} {r['category']:10} {r['format']:10} {r['description'][:48]}")

print("\n== 4. mis-brand suspects (for the record) ==")
for code in ("PCF019", "PCF022", "PCF056", "PCF069", "TGC006"):
    for r in rows:
        if r["code"] == code:
            print(f"  {code} {r['brand']!r} upc={r['upc']!r} {r['description'][:56]!r}")
print("\n(read-only; nothing was written)")
