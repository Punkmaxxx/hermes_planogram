#!/usr/bin/env python3
"""Find and fix canned goods misassigned to frozen-meal/carton formats.
The can formats are can5/can10/can12slim/can12std/can15/can16 — anything
else on a product whose description says 'chili/refried/beans/soup' in a
frozen category is a miscategorized can."""
from __future__ import annotations

import csv
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GO = "--go" in sys.argv

# read can15 dims from formats.csv
fmt_dims: dict[str, tuple[int, int, int, int]] = {}
with (ROOT / "data/formats.csv").open(newline="") as fh:
    for row in csv.DictReader(fh):
        fmt_dims[row["code"]] = (int(row["width_mm"]), int(row["height_mm"]),
                                 int(row["depth_mm"]), int(row["weight_g"]))

CAN_FORMATS = {"can5", "can10", "can12slim", "can12std", "can15", "can16",
               "canOlive"}
TARGET_FORMAT = "can15"
TARGET_DIMS = fmt_dims.get(TARGET_FORMAT, (75, 110, 75, 460))

# patterns that indicate a canned good (not a frozen meal)
CAN_PATTERNS = re.compile(
    r"\bchili\b(?!.*\bmac\b)(?!.*\bbowl\b)"
    r"|\brefried\b"
    r"|\bbaked beans\b"
    r"|\blentil soup\b"
    r"|\btomato soup\b"
    r"|\bblack bean\b.*\bchili\b"
    r"|\bcanned\b",
    re.I)
# patterns that indicate a genuine frozen meal
FROZEN_PATTERNS = re.compile(
    r"\bbake\b|\bbowl\b|\bwrap\b|\bburrito\b|\bpizza\b"
    r"|\bmac\b|\bscramble\b|\benchilada\b|\bquesadilla\b", re.I)

con = sqlite3.connect(ROOT / "planogram.db")
con.row_factory = sqlite3.Row
rows = [dict(r) for r in con.execute(
    "SELECT id, code, brand, description, category, format,"
    " width_mm, height_mm, depth_mm, weight_g, verified"
    " FROM product WHERE category LIKE '%rozen%' OR category LIKE '%anned%'"
    " ORDER BY code")]

print(f"scanning {len(rows)} frozen/canned rows\n")

fixes = []
for r in rows:
    desc = r["description"] or ""
    fmt = r["format"] or ""
    is_can = bool(CAN_PATTERNS.search(desc)) and not FROZEN_PATTERNS.search(desc)
    wrong_fmt = fmt not in CAN_FORMATS
    oversized = r["height_mm"] > 160  # a 15oz can is ~110mm; anything >160 is wrong
    if is_can and (wrong_fmt or oversized):
        fixes.append(r)
        print(f"  FIX {r['code']:8} {r['brand'][:14]:14} fmt={fmt:12}"
              f" dims={r['width_mm']}×{r['height_mm']}×{r['depth_mm']}"
              f" w={r['weight_g']}g  {desc[:48]}")
    elif is_can:
        print(f"  ok  {r['code']:8} {r['brand'][:14]:14} fmt={fmt:12}"
              f" dims={r['width_mm']}×{r['height_mm']}  {desc[:48]}")

print(f"\n{len(fixes)} rows need format correction")

if not fixes:
    print("nothing to fix")
    sys.exit(0)

if not GO:
    print(f"\nproposed: format -> {TARGET_FORMAT},"
          f" dims -> {TARGET_DIMS[0]}×{TARGET_DIMS[1]}×{TARGET_DIMS[2]}"
          f" weight -> {TARGET_DIMS[3]}g")
    print("DRY RUN — re-run with --go")
    sys.exit(0)

for r in fixes:
    w, h, d, wt = TARGET_DIMS
    con.execute(
        "UPDATE product SET format = ?, width_mm = ?, height_mm = ?,"
        " depth_mm = ?, weight_g = ?, category = 'Canned', verified = 0"
        " WHERE id = ?",
        (TARGET_FORMAT, w, h, d, wt, r["id"]))
con.commit()
print(f"fixed {len(fixes)} rows: format={TARGET_FORMAT},"
      f" dims={TARGET_DIMS[0]}×{TARGET_DIMS[1]}×{TARGET_DIMS[2]},"
      f" weight={TARGET_DIMS[3]}g, category='Canned', verified=0")
con.close()
print("90_fix_cans: OK")
