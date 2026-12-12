# ruff: noqa
#!/usr/bin/env python3
"""Campaign close: full untruncated dump of every remaining blank row,
plus a category-page-artifact heuristic. Read-only."""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
con = sqlite3.connect(ROOT / "planogram.db")
con.row_factory = sqlite3.Row
rows = [dict(r) for r in con.execute(
    "SELECT code, brand, description, category, format, source_url"
    " FROM product WHERE (upc IS NULL OR upc = '') ORDER BY code")]
print(f"== {len(rows)} remaining blanks (full descriptions) ==\n")
for r in rows:
    print(f"{r['code']:8} {r['brand'][:18]:18} {r['category'][:14]:14}"
          f" {r['format']:10} {r['description']}")

# Category-page artifacts: title reads like navigation, not a product.
NAV = re.compile(
    r"^(flour|cereal|snacks|baking|pancakes?|grains|seeds|beans)\b"
    r"[\w\s&-]{0,40}$", re.I)
WORDS = {"flour", "cereal", "snacks", "baking", "beans", "grains", "seeds",
         "pancakes", "waffle", "gluten", "free", "hot", "cold", "organic"}
suspects = []
for r in rows:
    d = (r["description"] or "").strip()
    words = set(d.lower().split())
    if len(d.split()) <= 5 and len(words & WORDS) >= max(2, len(words) - 1):
        suspects.append(r)
print(f"\n== {len(suspects)} category-page-artifact suspects ==\n")
for r in suspects:
    print(f"  {r['code']}  {r['description']!r}  fmt={r['format']!r}")
print("\n(read-only; nothing was written)")
