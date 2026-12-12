# ruff: noqa
#!/usr/bin/env python3
"""Batch-fetch real weights from Open Food Facts using brand-level queries.

Instead of querying UPC by UPC (slow), queries OFF's search API by brand
to get all products at once, then matches them to our catalogue by barcode.

Usage:
    python tools/batch_off_weights.py                           # all brands
    python tools/batch_off_weights.py --brand "Woodstock"       # one brand
    python tools/batch_off_weights.py --dry-run                 # report only
"""

from __future__ import annotations

import json
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from collections import defaultdict

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "planogram.db"
UA = "PlanogramDimFetcher/1.0"
DELAY = 2.0  # seconds between brand queries

# Brands that have 12-digit UPCs in our catalogue — query OFF by brand tag
BRAND_TAGS = {
    "Woodstock": "woodstock",
    "Field Day": "field-day",
    "Bob's Red Mill": "bobs-red-mill",
    "Lesser Evil": "lesser-evil",
    "Annie's": "annies",
    "Cascadian Farm": "cascadian-farm",
    "Liquid Death": "liquid-death",
    "Pacific Foods": "pacific-foods",
    "King Arthur": "king-arthur",
    "Amy's": "amys",
    "Back to Nature": "back-to-nature",
    "Patagonia Provisions": "patagonia-provisions",
    "Late July": "late-july",
    "Rao's": "raos",
    "Boulder Canyon": "boulder-canyon",
    "La Croix": "la-croix",
    "Waterloo": "waterloo",
    "Native Forest": "native-forest",
    "Simple Mills": "simple-mills",
    "Mi Nina": "mi-nina",
    "Arrowhead Mills": "arrowhead-mills",
    "Boom Chicka Pop": "boom-chicka-pop",
    "Flackers": "flackers",
    "The Good Crisp Company": "the-good-crisp-company",
    "Nixie": "nixie",
}


def query_brand(tag: str, page: int = 1) -> list[dict]:
    """Query OFF search API for all products of a brand."""
    params = {
        "brands_tags": tag,
        "fields": "code,product_name,product_quantity,product_quantity_unit,width,height,depth",
        "page_size": 100,
        "page": page,
        "json": 1,
    }
    url = "https://world.openfoodfacts.org/cgi/search.pl?" + urllib.parse.urlencode(params)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.loads(r.read())
            return data.get("products", [])
    except Exception as e:
        print(f"    query error: {e}", file=sys.stderr)
        return []


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--brand")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    con = sqlite3.connect(DB)
    
    # Build UPC -> product mapping from our catalogue
    ours = con.execute(
        "SELECT id, code, upc, brand, weight_g, verified FROM product "
        "WHERE LENGTH(upc) >= 12 AND verified = 0"
    ).fetchall()
    
    our_by_upc = {}
    for pid, code, upc, brand, wt, verified in ours:
        clean = "".join(c for c in upc if c.isdigit())
        if clean:
            our_by_upc[clean] = (pid, code, brand, wt)
    
    print(f"Our catalogue: {len(ours)} unverified products with 12-digit UPCs")
    print(f"Unique UPCs to match: {len(our_by_upc)}")
    
    # Determine which brands to query
    brands_to_query = []
    if a.brand:
        if a.brand in BRAND_TAGS:
            brands_to_query = [(a.brand, BRAND_TAGS[a.brand])]
        else:
            print(f"Unknown brand: {a.brand}")
            return 1
    else:
        brands_to_query = sorted(BRAND_TAGS.items())
    
    total_updated = 0
    total_matched = 0
    
    for brand_name, tag in brands_to_query:
        print(f"\n=== {brand_name} (tag: {tag}) ===")
        
        all_products = []
        page = 1
        while True:
            results = query_brand(tag, page)
            if not results:
                break
            all_products.extend(results)
            if len(results) < 100:
                break
            page += 1
            time.sleep(1.0)
        
        print(f"  Found {len(all_products)} products on OFF")
        
        if not all_products:
            time.sleep(DELAY)
            continue
        
        # Match by barcode
        matched = 0
        for p in all_products:
            off_code = p.get("code", "")
            if not off_code:
                continue
            off_clean = "".join(c for c in off_code if c.isdigit())
            if off_clean not in our_by_upc:
                continue
            
            pid, code, brand, cur_wt = our_by_upc[off_clean]
            
            qty = p.get("product_quantity")
            if not qty or float(qty) <= 0:
                continue
            
            new_wt = int(float(qty))
            if new_wt == cur_wt:
                continue
            
            # Check for physical dimensions
            dims = {}
            for dim_key in ("width", "height", "depth"):
                val = p.get(dim_key)
                if val is not None and float(val) > 0:
                    dims[dim_key] = int(float(val))
            
            matched += 1
            
            updates = ["weight_g = ?", "verified = 1"]
            params = [new_wt]
            
            for dim_key, dim_val in dims.items():
                updates.append(f"{dim_key}_mm = ?")
                params.append(dim_val)
            
            params.append(pid)
            
            dim_str = f", dims={dims}" if dims else ""
            print(f"    {code:>8}  weight: {cur_wt}g → {new_wt}g{dim_str}")
            
            if not a.dry_run:
                con.execute(f"UPDATE product SET {', '.join(updates)} WHERE id = ?", params)
        
        if matched > 0 and not a.dry_run:
            con.commit()
        
        print(f"  Matched: {matched}")
        total_matched += matched
        total_updated += matched
        
        time.sleep(DELAY)
    
    con.close()
    
    print(f"\n{'Dry run: ' if a.dry_run else ''}Total matched: {total_matched}")
    return 0


if __name__ == "__main__":
    sys.exit(main())