#!/usr/bin/env python3
"""Seed the database with common grocery fixture presets.

Run with: PYTHONPATH=src python tools/seed_fixtures.py
Uses the existing planogram.db, creates fixtures if they don't already exist.
"""

import sqlite3
from pathlib import Path

FIXTURES = [
    # name, width_mm, height_mm, notes
    ("Gondola 48in Standard", 1219, 1829, "48\" wide x 72\" tall gondola — standard grocery aisle"),
    ("Gondola 48in Short", 1219, 1372, "48\" wide x 54\" tall — low-profile gondola"),
    ("Gondola 60in Standard", 1524, 1829, "60\" wide x 72\" tall — wide grocery aisle"),
    ("Gondola 36in Standard", 914, 1829, "36\" wide x 72\" tall — narrow grocery aisle"),
    ("Endcap 48in", 1219, 1829, "48\" wide endcap display"),
    ("Endcap 36in", 914, 1829, "36\" wide endcap display"),
    ("Cooler 48in", 1219, 2134, "48\" wide refrigerated case"),
    ("Freezer 48in", 1219, 2134, "48\" wide frozen case"),
    ("Checkout 24in", 610, 914, "24\" wide impulse rack"),
    ("Bulk Bin 36in", 914, 1219, "36\" wide bulk goods fixture"),
]


def seed(db_path: str) -> int:
    db = sqlite3.connect(db_path)
    existing = {r[0] for r in db.execute("SELECT name FROM fixture").fetchall()}
    created = 0
    for name, w, h, _notes in FIXTURES:
        if name not in existing:
            db.execute(
                "INSERT INTO fixture (name, width_mm, height_mm) VALUES (?, ?, ?)",
                (name, w, h),
            )
            created += 1
            print(f"  Created: {name} ({w}×{h}mm)")
        else:
            print(f"  Skipped (exists): {name}")
    db.commit()
    db.close()
    return created


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    db_path = str(root / "planogram.db")
    print(f"Seeding fixtures in {db_path}...")
    n = seed(db_path)
    print(f"Done. Created {n} new fixtures.")