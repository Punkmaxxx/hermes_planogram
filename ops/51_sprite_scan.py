# ruff: noqa
#!/usr/bin/env python3
"""Sprite gap scan after manual purging: missing per product, orphans,
gap queue written for the fetch campaign. Read-only except the CSV."""
from __future__ import annotations

import csv
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPRITES = ROOT / "web/sprites"
have = {p.stem for p in SPRITES.glob("*.webp")} if SPRITES.exists() else set()
con = sqlite3.connect(ROOT / "planogram.db")
con.row_factory = sqlite3.Row
products = [dict(r) for r in con.execute(
    "SELECT code, brand, category, format, description FROM product ORDER BY code")]
codes = {r["code"] for r in products}

missing = [r for r in products if r["code"] not in have]
orphans = sorted(have - codes)
print(f"sprites on disk: {len(have)}   products: {len(products)}")
print(f"missing sprites: {len(missing)}   orphan sprites: {len(orphans)}")

from collections import Counter  # noqa: E402
print("\nmissing by brand:")
for b, n in Counter(r["brand"] for r in missing).most_common():
    print(f"  {n:4}  {b}")

if orphans:
    print("\norphan sprite files (no product):")
    for o in orphans[:40]:
        print(f"  {o}")

with (ROOT / "data/sprite_gaps.csv").open("w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=["code", "brand", "category", "format",
                                       "description"], lineterminator="\n")
    w.writeheader()
    w.writerows(missing)
print(f"\nwrote data/sprite_gaps.csv ({len(missing)} rows) — input for the fetch campaign")
