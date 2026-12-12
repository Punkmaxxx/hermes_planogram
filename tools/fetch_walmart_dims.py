# ruff: noqa
#!/usr/bin/env python3
"""Fetch product dimensions from Walmart product data via third-party APIs.

Walmart Marketplace API requires seller credentials. Third-party APIs
provide access to public Walmart product data including package dimensions.

Supported providers (choose one):
  1. OpenWeb Ninja / Real-Time Walmart Data (RapidAPI)
     - Free tier: 100 requests/month, no credit card
     - https://rapidapi.com/letscrape-6bRBa3QguO5/api/real-time-walmart-data1
     - Product details include specifications with dimensions

  2. ReefAPI
     - Free tier: 1,000 credits, no card required
     - https://reefapi.com/docs/walmart
     - product_detail endpoint returns full specs

  3. BlueCart API (Traject Data)
     - Free tier available with API key
     - https://docs.trajectdata.com/bluecartapi/walmart-product-data-api/overview
     - Returns dimensions in product specifications

Usage:
    # Set your API provider and key in environment variables:
    export WALMART_API_PROVIDER=rapidapi
    export RAPIDAPI_KEY=your_key_here

    # Or use ReefAPI:
    export WALMART_API_PROVIDER=reefapi
    export REEFAPI_KEY=your_key_here

    # Run the fetcher:
    python tools/fetch_walmart_dims.py
    python tools/fetch_walmart_dims.py --brand "Field Day"
    python tools/fetch_walmart_dims.py --limit 50
    python tools/fetch_walmart_dims.py --dry-run
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "planogram.db"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36"
DELAY = 1.5

# Parse dimension strings like "3.00 x 6.00 x 8.00 Inches" or "0.75 x 3.00 x 7.50 in"
DIM_RE = re.compile(
    r'(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*(?:inches|inch|in)',
    re.I
)

# Parse weight strings
WT_RE = re.compile(r'(\d+(?:\.\d+)?)\s*(?:pounds?|lbs?|ounces?|oz)', re.I)


def parse_dims(text: str) -> tuple[int, int, int] | None:
    """Extract width, height, depth in mm from a dimension string."""
    m = DIM_RE.search(text)
    if m:
        w, h, d = float(m.group(1)), float(m.group(2)), float(m.group(3))
        # Convert inches to mm
        return (int(w * 25.4), int(h * 25.4), int(d * 25.4))
    return None


def parse_weight(text: str) -> int | None:
    """Extract weight in grams."""
    m = WT_RE.search(text)
    if m:
        val = float(m.group(1))
        unit = m.group(2).lower()
        if unit in ('pound', 'lb', 'pounds', 'lbs'):
            return int(val * 453.592)
        elif unit in ('ounce', 'oz', 'ounces'):
            return int(val * 28.3495)
    return None


def is_reasonable(w: int, h: int, d: int) -> bool:
    """Check if dimensions are physically reasonable for a grocery product."""
    if w <= 0 or h <= 0 or d <= 0:
        return False
    if w > 500 or h > 500 or d > 500:
        return False
    if w < 15 or h < 15 or d < 15:
        return False
    if max(w, h, d) / max(min(w, h, d), 1) > 10:
        return False
    return True


def search_rapidapi(upc: str, api_key: str) -> dict | None:
    """Search Walmart via OpenWeb Ninja / RapidAPI."""
    url = f"https://real-time-walmart-data1.p.rapidapi.com/product-search?query={upc}&page=1"
    try:
        req = urllib.request.Request(url, headers={
            "x-rapidapi-key": api_key,
            "x-rapidapi-host": "real-time-walmart-data1.p.rapidapi.com",
            "User-Agent": UA,
        })
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read())
            items = data.get("data", {}).get("products", [])
            if items:
                return items[0]
            return None
    except Exception as e:
        print(f"    RapidAPI error: {e}", file=sys.stderr)
        return None


def search_reefapi(upc: str, api_key: str) -> dict | None:
    """Search Walmart via ReefAPI."""
    url = f"https://reefapi.com/walmart/v1/search?q={upc}"
    try:
        req = urllib.request.Request(url, headers={
            "x-api-key": api_key,
            "User-Agent": UA,
        })
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read())
            items = data.get("results", [])
            if items:
                return items[0]
            return None
    except Exception as e:
        print(f"    ReefAPI error: {e}", file=sys.stderr)
        return None


def extract_dims_from_product(product: dict) -> dict[str, int]:
    """Extract dimensions and weight from a Walmart product record."""
    dims = {}
    
    # Check top-level fields
    for field in ('dimensions', 'package_dimensions', 'item_dimensions'):
        val = product.get(field, '')
        if val:
            parsed = parse_dims(str(val))
            if parsed:
                dims['width_mm'], dims['height_mm'], dims['depth_mm'] = parsed
    
    # Check specifications/attributes
    for spec_key in ('specifications', 'product_attributes', 'attributes', 'features'):
        specs = product.get(spec_key, [])
        if isinstance(specs, list):
            for spec in specs:
                name = str(spec.get('name', spec.get('key', '')))
                val = str(spec.get('value', spec.get('val', '')))
                combined = f"{name} {val}"
                
                if 'width_mm' not in dims:
                    parsed = parse_dims(combined)
                    if parsed:
                        dims['width_mm'], dims['height_mm'], dims['depth_mm'] = parsed
                
                if 'weight_g' not in dims:
                    wt = parse_weight(combined)
                    if wt:
                        dims['weight_g'] = wt
                        
    # Check weight fields
    for wt_field in ('weight', 'package_weight', 'item_weight'):
        val = product.get(wt_field, '')
        if val and 'weight_g' not in dims:
            wt = parse_weight(str(val))
            if wt:
                dims['weight_g'] = wt
    
    return dims


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--brand")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    # Determine provider
    provider = os.environ.get("WALMART_API_PROVIDER", "").lower()
    api_key = ""
    
    if provider == "rapidapi":
        api_key = os.environ.get("RAPIDAPI_KEY", "")
        if not api_key:
            print("Set RAPIDAPI_KEY environment variable")
            return 1
    elif provider == "reefapi":
        api_key = os.environ.get("REEFAPI_KEY", "")
        if not api_key:
            print("Set REEFAPI_KEY environment variable")
            return 1
    else:
        print("Set WALMART_API_PROVIDER to 'rapidapi' or 'reefapi'")
        print("")
        print("Free API signup links:")
        print("  RapidAPI (100 free req/mo): https://rapidapi.com/letscrape-6bRBa3QguO5/api/real-time-walmart-data1")
        print("  ReefAPI (1000 free credits): https://reefapi.com/docs/walmart")
        return 1

    con = sqlite3.connect(DB)
    
    # Get unverified products with 12-digit UPCs
    query = ("SELECT id, code, upc, brand, width_mm, height_mm, depth_mm, weight_g, verified "
             "FROM product WHERE LENGTH(upc) >= 12 AND verified = 0")
    params = []
    if a.brand:
        query += " AND brand = ?"
        params.append(a.brand)
    query += " ORDER BY brand, code"
    
    products = con.execute(query, params).fetchall()
    if a.limit:
        products = products[:a.limit]
    
    print(f"Processing {len(products)} products via Walmart {provider} API...\n")
    
    updated = 0
    not_found = 0
    
    for pid, code, upc, brand, cur_w, cur_h, cur_d, cur_wt, verified in products:
        clean = "".join(c for c in upc if c.isdigit())
        print(f"  {code:>8}  {brand:20}  UPC={clean}", end="")
        
        # Search by UPC
        if provider == "rapidapi":
            product = search_rapidapi(clean, api_key)
        else:
            product = search_reefapi(clean, api_key)
        
        if product is None:
            print("  → not found")
            not_found += 1
            time.sleep(DELAY)
            continue
        
        dims = extract_dims_from_product(product)
        if not dims:
            print("  → no dimensions on Walmart")
            not_found += 1
            time.sleep(DELAY)
            continue
        
        # Build update
        updates = []
        params_list = []
        
        if 'width_mm' in dims and dims['width_mm'] != cur_w:
            if is_reasonable(dims['width_mm'], dims.get('height_mm', cur_h), dims.get('depth_mm', cur_d)):
                updates.append("width_mm = ?")
                params_list.append(dims['width_mm'])
        if 'height_mm' in dims and dims['height_mm'] != cur_h:
            updates.append("height_mm = ?")
            params_list.append(dims['height_mm'])
        if 'depth_mm' in dims and dims['depth_mm'] != cur_d:
            updates.append("depth_mm = ?")
            params_list.append(dims['depth_mm'])
        if 'weight_g' in dims and dims['weight_g'] != cur_wt:
            updates.append("weight_g = ?")
            params_list.append(dims['weight_g'])
        
        if not updates:
            print("  → matches current values")
            not_found += 1
            time.sleep(DELAY)
            continue
        
        updates.append("verified = 1")
        params_list.append(pid)
        
        if not a.dry_run:
            con.execute(f"UPDATE product SET {', '.join(updates)} WHERE id = ?", params_list)
            con.commit()
        
        dim_str = f" {dims.get('width_mm','?')}×{dims.get('height_mm','?')}×{dims.get('depth_mm','?')}mm"
        wt_str = f" {dims.get('weight_g','?')}g" if 'weight_g' in dims else ""
        print(f"  → updated{dim_str}{wt_str}")
        updated += 1
        
        time.sleep(DELAY)
    
    con.close()
    print(f"\nDone: {updated} updated, {not_found} not found")
    return 0


if __name__ == "__main__":
    sys.exit(main())