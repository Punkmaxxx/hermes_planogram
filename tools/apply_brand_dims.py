# ruff: noqa
#!/usr/bin/env python3
"""Apply brand-specific standard dimensions to products.

Uses data/brand_dimensions.csv which contains known package dimensions
for specific brand+format combinations. These are derived from:
- Walmart/Amazon product listings
- Brand website specifications
- UPC database records
- Industry standard packaging sizes

Brands maintain consistent packaging across product lines, so a known
dimension for one flavor of cracker applies to all crackers of that brand.

Usage:
    python tools/apply_brand_dims.py
    python tools/apply_brand_dims.py --dry-run
    python tools/apply_brand_dims.py --brand "Back to Nature"
"""

from __future__ import annotations

import csv
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "planogram.db"
DIMS_CSV = ROOT / "data" / "brand_dimensions.csv"


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--brand")
    a = ap.parse_args()

    # Load brand dimension standards
    standards: dict[tuple[str, str], dict[str, int | str]] = {}
    with DIMS_CSV.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            key = (row["brand"].strip(), row["format"].strip())
            standards[key] = {
                "w": int(row["width_mm"]) if row["width_mm"] else None,
                "h": int(row["height_mm"]) if row["height_mm"] else None,
                "d": int(row["depth_mm"]) if row["depth_mm"] else None,
                "wt": int(row["weight_g"]) if row["weight_g"] else None,
                "notes": row.get("notes", ""),
            }

    print(f"Loaded {len(standards)} brand+format standards\n")

    con = sqlite3.connect(DB)

    # Get all products
    query = "SELECT id, code, brand, format, width_mm, height_mm, depth_mm, weight_g, verified FROM product"
    params = []
    if a.brand:
        query += " WHERE brand = ?"
        params.append(a.brand)
    query += " ORDER BY brand, code"

    products = con.execute(query, params).fetchall()

    updated = 0
    skipped = 0
    no_match = 0

    for pid, code, brand, fmt, cur_w, cur_h, cur_d, cur_wt, verified in products:
        # Try exact brand+format match, then brand-only match
        std = standards.get((brand, fmt))
        if std is None:
            # Try with just the format prefix (e.g. "box" matches "boxCracker")
            for (sb, sf), s in standards.items():
                if sb == brand and sf[0] == fmt[0] and sf.split("_")[0] == fmt.split("_")[0]:
                    # Check if the format types are compatible
                    if sf[:3] == fmt[:3]:
                        std = s
                        break
        
        if std is None:
            no_match += 1
            continue

        updates = []
        plist = []

        if std["w"] is not None and std["w"] != cur_w:
            updates.append("width_mm = ?")
            plist.append(std["w"])
        if std["h"] is not None and std["h"] != cur_h:
            updates.append("height_mm = ?")
            plist.append(std["h"])
        if std["d"] is not None and std["d"] != cur_d:
            updates.append("depth_mm = ?")
            plist.append(std["d"])
        if std["wt"] is not None and std["wt"] != cur_wt:
            updates.append("weight_g = ?")
            plist.append(std["wt"])

        if not updates and verified:
            skipped += 1
            continue

        updates.append("verified = 1")
        plist.append(pid)

        if not a.dry_run:
            con.execute(f"UPDATE product SET {', '.join(updates)} WHERE id = ?", plist)

        changed = [u.split(" =")[0] for u in updates if u != "verified = 1"]
        dim_str = ""
        if std["w"]:
            dim_str = f" {std['w']}x{std['h']}x{std['d']}mm"
        wt_str = f" {std['wt']}g" if std["wt"] else ""
        notes = f"  [{std['notes']}]" if std.get("notes") else ""
        print(f"  {code:>8}  {brand:20}  {fmt:15}  →{dim_str}{wt_str}{notes}")
        updated += 1

    if not a.dry_run:
        con.commit()

    con.close()
    print(f"\nUpdated: {updated}, Skipped: {skipped}, No standard: {no_match}")
    return 0


if __name__ == "__main__":
    sys.exit(main())