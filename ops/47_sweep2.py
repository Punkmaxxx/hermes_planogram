# ruff: noqa
#!/usr/bin/env python3
"""Sweep v2: token-based cross-brand scan (no substring traps), generic-token
stoplist, full category-contradiction and brand-census sections. Read-only."""
from __future__ import annotations

import csv
import re
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
rows = list(csv.DictReader((ROOT / "data/catalogue.csv").open(newline="")))
GENERIC = {"kettle", "chips", "brand", "farms", "farm", "foods", "food",
           "mills", "mill", "creek", "valley", "orchard", "kitchen",
           "company", "natural", "naturals", "co", "the"}

def toks(s: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", (s or "").lower()) if t}

brands = sorted({r["brand"] for r in rows if r["brand"] and r["brand"] != "Gap"})
brand_tokens: dict[str, set[str]] = {b: toks(b) - GENERIC for b in brands}
skipped = [b for b in brands if not brand_tokens[b]]
usable = {b: t for b, t in brand_tokens.items() if t}
print(f"brands: {len(brands)}; skipped as all-generic: {skipped}")

print("\n== 1. cross-brand token hits (word-level, no substring traps) ==")
hits = 0
for r in rows:
    dtoks = toks(r["description"])
    for b, bt in usable.items():
        if b != r["brand"] and bt <= dtoks:
            hits += 1
            print(f"  {r['code']:8} says {b!r} (brand {r['brand']!r}):"
                  f" {r['description'][:64]}")
if not hits:
    print("  none")
print(f"  total: {hits}")

print("\n== 2. category contradictions ==")
CONTRA = [
    (r"shampoo|conditioner|deodorant|hand soap", "Personal Care"),
    (r"dishwasher|laundry|trash bag|\bcleaner\b", "Household"),
    (r"gelato|ice cream", "Frozen Desserts"),
    (r"\basparagus\b", "Produce"),
    (r"seaweed|kombu|wakame|nori", "Grocery"),
    (r"sparkling water|sparkling soda", "Beverages"),
]
for pat, expected in CONTRA:
    for r in rows:
        if re.search(pat, r["description"] or "", re.I) \
                and r["category"] != expected:
            print(f"  {r['code']:8} {r['category']:14} vs {expected:14}"
                  f" {r['description'][:52]}")

print("\n== 3. brand census ==")
for b, n in Counter(r["brand"] for r in rows).most_common():
    print(f"  {n:5}  {b}")

print("\n== 4. suspicious formats (liquid/sparkling in bag/box formats) ==")
for r in rows:
    d = (r["description"] or "").lower()
    if ("sparkling" in d or "soda" in d) and r["format"].startswith("bag"):
        print(f"  {r['code']:8} fmt={r['format']:10} {r['description'][:52]}")
print("\n(read-only; nothing was written)")
