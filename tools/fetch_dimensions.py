# ruff: noqa
#!/usr/bin/env python3
"""Fetch real product dimensions from Open Food Facts and other sources.

For every product in the catalogue, looks up the barcode on Open Food Facts
and records whatever measurements are available: weight, and if present,
physical dimensions (width/height/depth). Products without a barcode are skipped.

Updates the database in-place; already-verified products are skipped unless --force.

Usage:
    python tools/fetch_dimensions.py                    # all unverified products with UPCs
    python tools/fetch_dimensions.py --brand "Field Day" # specific brand
    python tools/fetch_dimensions.py --limit 50          # first N products
    python tools/fetch_dimensions.py --force             # re-fetch even verified products
"""

from __future__ import annotations

import csv
import json
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "planogram.db"
CATALOGUE = ROOT / "data" / "catalogue.csv"
UA = "PlanogramDimensionFetcher/1.0 (personal use)"
DELAY = 1.0  # seconds between OFF requests to avoid rate limiting
MAX_PRODUCTS = 100  # per batch to avoid rate limiting

# OFF API v2 fields we care about
FIELDS = "product_name,brands,product_quantity,product_quantity_unit,quantity," \
         "width,height,depth,packaging,packaging_text,categories_tags"


def fetch_off(upc: str) -> dict | None:
    """Fetch product data from Open Food Facts by UPC."""
    url = f"https://world.openfoodfacts.org/api/v2/product/{upc}.json"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read())
            return data.get("product")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        print(f"    OFF HTTP {e.code} for {upc}", file=sys.stderr)
        return None
    except (OSError, json.JSONDecodeError) as e:
        print(f"    OFF error for {upc}: {e}", file=sys.stderr)
        return None


def extract_dimensions(product: dict) -> dict:
    """Extract dimension data from an OFF product dict."""
    result = {}
    
    # Weight
    qty = product.get("product_quantity")
    if qty and float(qty) > 0:
        result["weight_g"] = int(float(qty))
    
    # Physical dimensions (rarely present in OFF)
    for dim in ("width", "height", "depth"):
        val = product.get(dim)
        if val is not None and float(val) > 0:
            # OFF stores dimensions in mm
            result[f"{dim}_mm"] = int(float(val))
    
    # Packaging info
    packaging = product.get("packaging_text") or product.get("packaging") or ""
    if packaging:
        result["packaging"] = packaging.strip()[:200]
    
    return result


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser(description="Fetch product dimensions from Open Food Facts")
    ap.add_argument("--brand", help="Only this brand")
    ap.add_argument("--limit", type=int, default=MAX_PRODUCTS, help="Max products to process")
    ap.add_argument("--force", action="store_true", help="Re-fetch even verified products")
    ap.add_argument("--dry-run", action="store_true", help="Report only, no DB writes")
    args = ap.parse_args()

    # Connect to DB
    con = sqlite3.connect(DB)
    
    # Get products
    query = "SELECT id, code, upc, brand, description, weight_g, verified FROM product"
    params: list = []
    if args.brand:
        query += " WHERE brand = ?"
        params.append(args.brand)
    elif not args.force:
        query += " WHERE verified = 0"
    
    query += " ORDER BY brand, code"
    products = con.execute(query, params).fetchall()
    
    # Filter to products with UPCs
    products = [p for p in products if p[2] and p[2].strip()]
    if args.limit:
        products = products[:args.limit]
    
    print(f"Processing {len(products)} products...")
    
    updated = 0
    skipped = 0
    found_weight = 0
    found_dims = 0
    not_found = 0
    
    for pid, code, upc, brand, desc, cur_weight, verified in products:
        if verified and not args.force:
            skipped += 1
            continue
        
        # Clean UPC (remove any non-digit chars)
        clean_upc = "".join(c for c in upc if c.isdigit())
        if len(clean_upc) < 8:
            not_found += 1
            continue
        
        print(f"  {code:>8}  {brand:20}  UPC={clean_upc}", end="")
        
        data = fetch_off(clean_upc)
        if data is None:
            print("  → not found on OFF")
            not_found += 1
            time.sleep(DELAY)
            continue
        
        dims = extract_dimensions(data)
        if not dims:
            print("  → no dimensions available")
            not_found += 1
            time.sleep(DELAY)
            continue
        
        # Build update
        updates = []
        update_params = []
        
        if "weight_g" in dims and (args.force or cur_weight != dims["weight_g"]):
            updates.append("weight_g = ?")
            update_params.append(dims["weight_g"])
            found_weight += 1
        
        for dim_key in ("width_mm", "height_mm", "depth_mm"):
            if dim_key in dims:
                updates.append(f"{dim_key} = ?")
                update_params.append(dims[dim_key])
                found_dims += 1
        
        if not updates:
            print("  → data matches current values")
            skipped += 1
            time.sleep(DELAY)
            continue
        
        # Mark as verified since we have real data
        updates.append("verified = 1")
        
        update_sql = f"UPDATE product SET {', '.join(updates)} WHERE id = ?"
        update_params.append(pid)
        
        if not args.dry_run:
            con.execute(update_sql, update_params)
            con.commit()
        
        changed = [u.split("=")[0].strip() for u in updates if u != "verified = 1"]
        print(f"  → updated {', '.join(changed)}")
        updated += 1
        time.sleep(DELAY)
    
    con.close()
    
    print(f"\nResults:")
    print(f"  Total processed: {len(products)}")
    print(f"  Updated: {updated}")
    print(f"  Skipped (no change): {skipped}")
    print(f"  Not found on OFF: {not_found}")
    print(f"  Weights found: {found_weight}")
    print(f"  Physical dimensions found: {found_dims}")
    
    return 0


if __name__ == "__main__":
    sys.exit(main())