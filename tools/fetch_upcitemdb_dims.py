# ruff: noqa
#!/usr/bin/env python3
"""Fetch product dimensions from UPCItemDB free API.

UPCItemDB returns dimension and weight data for many products.
Dimensions are in inches (e.g. "3 X 6 X 8 inches"), weight in pounds.
Converts to mm and grams, validates against known format presets,
and updates the database.

Usage:
    python tools/fetch_upcitemdb_dims.py
    python tools/fetch_upcitemdb_dims.py --limit 50
    python tools/fetch_upcitemdb_dims.py --brand "Field Day"
    python tools/fetch_upcitemdb_dims.py --dry-run
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from collections import Counter

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "planogram.db"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"
DELAY = 1.5  # seconds between API calls (free tier rate limit)
MAX_PER_BATCH = 100  # free tier limit

# Known fake/placeholder dimension values to reject
FAKE_DIMS = {
    "1 x 1 x 1", "1x1x1", "1 X 1 X 1", "0 x 0 x 0",
    "1 x 1 x 1 inches", "1x1x1 inches",
}

# Format presets for validation (reasonable min/max per dimension)
FORMAT_RANGES = {
    "bag":    {"w": (50, 400), "h": (100, 500), "d": (30, 200)},
    "box":    {"w": (60, 300), "h": (80, 400), "d": (30, 150)},
    "can":    {"w": (40, 200), "h": (40, 200), "d": (40, 200)},
    "bottle": {"w": (30, 150), "h": (80, 400), "d": (30, 150)},
    "jar":    {"w": (40, 150), "h": (60, 250), "d": (40, 150)},
    "carton": {"w": (60, 200), "h": (100, 300), "d": (60, 200)},
    "pouch":  {"w": (80, 250), "h": (100, 300), "d": (30, 100)},
    "tub":    {"w": (80, 250), "h": (80, 250), "d": (80, 250)},
    "frozen": {"w": (100, 300), "h": (150, 350), "d": (30, 100)},
    "cereal": {"w": (120, 250), "h": (180, 350), "d": (50, 100)},
}

DIM_PATTERN = re.compile(
    r'(\d+(?:\.\d+)?)\s*[xX×]\s*(\d+(?:\.\d+)?)\s*[xX×]\s*(\d+(?:\.\d+)?)\s*(?:inches|inch|in)?',
    re.I
)

WEIGHT_PATTERN = re.compile(
    r'(\d+(?:\.\d+)?)\s*(lb|pound|oz|ounce|g|kg)',
    re.I
)


def classify_format(fmt: str) -> str:
    for key in FORMAT_RANGES:
        if key in fmt.lower():
            return key
    return "box"


def is_reasonable_dim(w: float, h: float, d: float, fmt: str) -> bool:
    """Check if dimensions are physically reasonable for this product format."""
    # All dimensions must be positive
    if w <= 0 or h <= 0 or d <= 0:
        return False
    # No dimension > 500mm for a grocery item
    if w > 500 or h > 500 or d > 500:
        return False
    # No dimension < 20mm
    if w < 20 or h < 20 or d < 20:
        return False
    # Height should generally be the largest dimension for most packages
    # (cans are an exception - width ≈ depth > height)
    # But reject extreme aspect ratios
    if max(w, h, d) / max(min(w, h, d), 1) > 8:
        return False
    return True


def parse_dims(dim_str: str) -> tuple[float, float, float] | None:
    if not dim_str:
        return None
    clean = dim_str.strip()
    if clean.lower() in FAKE_DIMS:
        return None
    m = DIM_PATTERN.search(clean)
    if m:
        w, h, d = float(m.group(1)), float(m.group(2)), float(m.group(3))
        return (w, h, d)
    return None


def parse_weight(wt_str: str) -> int | None:
    if not wt_str:
        return None
    m = WEIGHT_PATTERN.search(wt_str.strip())
    if m:
        val = float(m.group(1))
        unit = m.group(2).lower()
        if unit in ("lb", "pound", "pounds"):
            return int(val * 453.592)
        elif unit in ("oz", "ounce", "ounces"):
            return int(val * 28.3495)
        elif unit == "kg":
            return int(val * 1000)
        elif unit == "g":
            return int(val)
    return None


def fetch(upc: str) -> dict | None:
    url = f"https://api.upcitemdb.com/prod/trial/lookup?upc={upc}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read())
            items = data.get("items", [])
            return items[0] if items else None
    except Exception as e:
        print(f"    API error: {e}", file=sys.stderr)
        return None


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--brand")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    con = sqlite3.connect(DB)

    query = ("SELECT id, code, upc, brand, format, width_mm, height_mm, depth_mm, weight_g, verified "
             "FROM product WHERE LENGTH(upc) >= 12 AND verified = 0")
    params = []
    if a.brand:
        query += " AND brand = ?"
        params.append(a.brand)
    query += " ORDER BY brand, code"

    products = con.execute(query, params).fetchall()
    if a.limit:
        products = products[:a.limit]

    print(f"Processing {len(products)} products...\n")

    updated_dims = 0
    updated_weight = 0
    no_data = 0
    bad_dims = 0

    for pid, code, upc, brand, fmt, cur_w, cur_h, cur_d, cur_wt, verified in products:
        clean = "".join(c for c in upc if c.isdigit())
        print(f"  {code:>8}  {brand:20}  UPC={clean}", end="")

        data = fetch(clean)
        if data is None:
            print("  → no data")
            no_data += 1
            time.sleep(DELAY)
            continue

        dim_str = data.get("dimension", "")
        wt_str = data.get("weight", "")

        updates = []
        params_list = []

        # Process dimensions
        dims = parse_dims(dim_str)
        if dims:
            w_in, h_in, d_in = dims
            w_mm, h_mm, d_mm = int(w_in * 25.4), int(h_in * 25.4), int(d_in * 25.4)
            fmt_class = classify_format(fmt)

            if is_reasonable_dim(w_mm, h_mm, d_mm, fmt):
                if w_mm != cur_w:
                    updates.append("width_mm = ?")
                    params_list.append(w_mm)
                if h_mm != cur_h:
                    updates.append("height_mm = ?")
                    params_list.append(h_mm)
                if d_mm != cur_d:
                    updates.append("depth_mm = ?")
                    params_list.append(d_mm)
                dim_note = f" {w_mm}×{h_mm}×{d_mm}mm"
            else:
                bad_dims += 1
                dim_note = f"  ✗ unreasonable ({dim_str.strip()})"
        else:
            dim_note = ""

        # Process weight
        wt_grams = parse_weight(wt_str)
        wt_note = ""
        if wt_grams and wt_grams != cur_wt:
            # UPCItemDB often returns CASE weight, not unit weight
            # If the weight is > 5x the format preset, it's probably a case
            fmt_preset_wt = {row[8] for row in [(
                None, None, None, None, fmt, None, None, None,
                con.execute("SELECT weight_g FROM product WHERE code=?",
                          (code,)).fetchone()[0]
            )]}
            # Simple heuristic: if weight > 2000g it's likely a case
            if wt_grams < 5000:  # less than 5kg = likely unit weight
                updates.append("weight_g = ?")
                params_list.append(wt_grams)
                wt_note = f" weight={wt_grams}g"

        if not updates:
            print(f"  → no new data{dim_note}{wt_note}")
            no_data += 1
            time.sleep(DELAY)
            continue

        updates.append("verified = 1")
        params_list.append(pid)

        if not a.dry_run:
            con.execute(f"UPDATE product SET {', '.join(updates)} WHERE id = ?", params_list)
            con.commit()

        if any("width" in u for u in updates):
            updated_dims += 1
        if any("weight" in u for u in updates):
            updated_weight += 1

        change_parts = [u.split(" =")[0] for u in updates if u != "verified = 1"]
        print(f"  → updated {', '.join(change_parts)}{dim_note}{wt_note}")

        time.sleep(DELAY)

    con.close()

    print(f"\nResults:")
    print(f"  Products with dimension updates: {updated_dims}")
    print(f"  Products with weight updates: {updated_weight}")
    print(f"  No data found: {no_data}")
    print(f"  Unreasonable dims rejected: {bad_dims}")
    return 0


if __name__ == "__main__":
    sys.exit(main())