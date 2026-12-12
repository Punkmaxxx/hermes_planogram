# ruff: noqa
#!/usr/bin/env python3
"""Brand-attribution sweep: cross-brand keyword scan, category contradictions,
and the full per-brand product dump. Read-only."""
from __future__ import annotations

import csv
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
rows = list(csv.DictReader((ROOT / "data/catalogue.csv").open(newline="")))
brands = sorted({r["brand"] for r in rows if r["brand"] and r["brand"] != "Gap"})
brand_tokens: dict[str, set[str]] = {
    b: {t for t in re.findall(r"[a-z0-9]+", b.lower()) if len(t) > 2}
    for b in brands
}

print("== 1. cross-brand keyword hits (a row mentioning another brand's name) ==")
hits = 0
for r in rows:
    d = (r["description"] or "").lower()
    for b, toks in brand_tokens.items():
        if b == r["brand"]:
            continue
        if toks and all(t in d for t in toks):
            hits += 1
            print(f"  {r['code']:8} says {b!r} but brand is {r['brand']!r}:"
                  f" {r['description'][:60]}")
if not hits:
    print("  none")
print(f"  total: {hits}")

print("\n== 2. category contradictions (product-type keyword vs category) ==")
CONTRA = [
    (r"shampoo|conditioner|deodorant|hand soap", "Personal Care"),
    (r"dishwasher|laundry|trash bag|cleaner", "Household"),
    (r"gelato|ice cream", "Frozen Desserts"),
    (r"\basparagus\b|\bproduce\b", "Produce"),
    (r"seaweed|kombu|wakame|nori", "Grocery"),
]
for pat, expected in CONTRA:
    for r in rows:
        if re.search(pat, r["description"] or "", re.I) \
                and r["category"] != expected:
            print(f"  {r['code']:8} {r['category']:12} vs {expected:14}"
                  f" {r['description'][:52]}")

print("\n== 3. per-brand product dump (paste-friendly, full detail) ==")
by_brand: dict[str, list[dict]] = defaultdict(list)
for r in rows:
    by_brand[r["brand"]].append(r)
for b in sorted(by_brand):
    print(f"\n### {b} ({len(by_brand[b])} rows)")
    for r in sorted(by_brand[b], key=lambda x: x["code"]):
        print(f"  {r['code']:8} {r['upc'] or '(blank)':14} {r['category'][:12]:12}"
              f" {r['format']:10} {r['description']}")

print("\n== 4. brand census ==")
for b, n in Counter(r["brand"] for r in rows).most_common():
    print(f"  {n:5}  {b}")
print("\n(read-only; nothing was written)")
