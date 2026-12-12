# ruff: noqa
#!/usr/bin/env python3
"""Multi-source product dimension fetcher.

Tries each product against known data sources in order:
  1. Brand website scraping (for brands with known product page patterns)
  2. Open Food Facts API (for weight data on real UPCs)

Records real measurements in the database and marks products as verified=1.

Usage:
    python tools/fetch_product_dims.py                    # all unverified products
    python tools/fetch_product_dims.py --brand "Field Day" # specific brand
    python tools/fetch_product_dims.py --limit 20          # first N products
    python tools/fetch_product_dims.py --force             # re-fetch verified too
"""

from __future__ import annotations

import csv
import json
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "planogram.db"
SOURCES = ROOT / "data/sprites/sources.csv"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
DELAY = 1.5

# Brand-specific scraper configurations
# Each entry: (domain_match, weight_pattern, dims_pattern, jsonld_check)
SCRAPERS: list[tuple] = [
    # Field Day - product pages with structured content
    ("fielddayproducts.com",
     r'(\d+(?:\.\d+)?)\s*(?:oz|OZ|ounce)\s*(?:\((\d+)\s*g\))?',
     r'(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*(?:in|inch|inches)',
     True),
    # Late July - product pages
    ("latejuly.com",
     r'(\d+(?:\.\d+)?)\s*(?:oz|OZ)\s*(?:\((\d+)\s*g\))?',
     r'(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*(?:in|inch)',
     True),
    # Bob's Red Mill
    ("bobsredmill.com",
     r'(\d+(?:\.\d+)?)\s*(?:oz|OZ|lb|LB)\s*(?:\((\d+)\s*g\))?',
     r'(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*(?:in|inch)',
     True),
    # King Arthur
    ("kingarthurbaking.com",
     r'(\d+(?:\.\d+)?)\s*(?:oz|OZ|lb|LB)\s*(?:\((\d+)\s*g\))?',
     r'(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*(?:in|inch)',
     True),
    # Annie's
    ("annies.com",
     r'(\d+(?:\.\d+)?)\s*(?:oz|OZ)\s*(?:\((\d+)\s*g\))?',
     r'(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*(?:in|inch)',
     True),
    # Amy's
    ("amys.com",
     r'(\d+(?:\.\d+)?)\s*(?:oz|OZ)\s*(?:\((\d+)\s*g\))?',
     r'(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*(?:in|inch)',
     True),
]

# General-purpose OFF API
OFF_URL = "https://world.openfoodfacts.org/api/v2/product/{}.json"
OFF_FIELDS = "product_name,product_quantity,product_quantity_unit,width,height,depth"


def fetch_page(url: str) -> str | None:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html"})
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.read().decode("utf-8", "replace")
    except Exception:
        return None


def fetch_off(upc: str) -> dict | None:
    url = OFF_URL.format(upc)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=10) as r:
            data = json.loads(r.read())
            return data.get("product")
    except Exception:
        return None


def extract_off_dims(product: dict) -> dict[str, int]:
    dims = {}
    qty = product.get("product_quantity")
    if qty and float(qty) > 0:
        dims["weight_g"] = int(float(qty))
    for dim_key in ("width", "height", "depth"):
        val = product.get(dim_key)
        if val is not None and float(val) > 0:
            dims[f"{dim_key}_mm"] = int(float(val))
    return dims


def scrape_brand_page(url: str, html: str, brand: str) -> dict[str, int]:
    dims = {}
    
    # Find the right scraper config
    scraper = None
    for domain, wp, dp, jc in SCRAPERS:
        if domain in url:
            scraper = (wp, dp, jc)
            break
    
    if scraper is None:
        # Generic patterns
        wp = r'(\d+(?:\.\d+)?)\s*(?:oz|OZ|ounce)\s*(?:\((\d+)\s*g\))?'
        dp = r'(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*(?:in|inch|inches)'
        jc = True
    else:
        wp, dp, jc = scraper
    
    # Weight from HTML
    wm = re.search(wp, html)
    if wm:
        grams = wm.group(2)
        if grams:
            dims["weight_g"] = int(grams)
        else:
            oz = float(wm.group(1))
            dims["weight_g"] = int(oz * 28.3495)
    
    # Physical dimensions from HTML
    dm = re.search(dp, html)
    if dm:
        dims["width_mm"] = int(float(dm.group(1)) * 25.4)
        dims["height_mm"] = int(float(dm.group(2)) * 25.4)
        dims["depth_mm"] = int(float(dm.group(3)) * 25.4)
    
    # Try JSON-LD
    if jc:
        jd = re.search(r'<script[^>]+type="application/ld\+json"[^>]*>(.*?)</script>', html, re.S)
        if jd:
            try:
                data = json.loads(jd.group(1))
                if isinstance(data, dict):
                    for ld_key, dim_key in [("depth", "depth_mm"), ("width", "width_mm"), ("height", "height_mm")]:
                        if dim_key in dims:
                            continue
                        val = data.get(ld_key)
                        if val is None:
                            val = data.get(ld_key, {}).get("value")
                        if val and float(val) > 0:
                            unit = data.get(ld_key, {}).get("unitCode", "")
                            if "MM" in unit:
                                dims[dim_key] = int(float(val))
                            elif "INH" in unit or "in" in unit.lower():
                                dims[dim_key] = int(float(val) * 25.4)
                            else:
                                dims[dim_key] = int(float(val))
                    # Weight from JSON-LD
                    if "weight_g" not in dims:
                        wt = data.get("weight") or data.get("weight", {}).get("value")
                        if wt and float(wt) > 0:
                            unit = data.get("weight", {}).get("unitCode", "")
                            if "GRM" in unit:
                                dims["weight_g"] = int(float(wt))
                            elif "LB" in unit:
                                dims["weight_g"] = int(float(wt) * 453.592)
                            elif "OZ" in unit:
                                dims["weight_g"] = int(float(wt) * 28.3495)
            except (json.JSONDecodeError, TypeError):
                pass
    
    return dims


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--brand", help="Only this brand")
    ap.add_argument("--limit", type=int, default=0, help="Max products")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--off-only", action="store_true", help="Only use Open Food Facts, no scraping")
    a = ap.parse_args()

    con = sqlite3.connect(DB)
    
    query = "SELECT id, code, upc, brand, description, weight_g, verified, source_url FROM product"
    params: list = []
    conditions = []
    if a.brand:
        conditions.append("brand = ?")
        params.append(a.brand)
    if not a.force:
        conditions.append("verified = 0")
    if conditions:
        query += " WHERE " + " AND ".join(conditions)
    query += " ORDER BY brand, code"
    
    products = con.execute(query, params).fetchall()
    if a.limit:
        products = products[:a.limit]
    
    print(f"Processing {len(products)} products...")
    
    updated = 0
    skipped = 0
    
    for pid, code, upc, brand, desc, cur_wt, verified, source_url in products:
        dims: dict[str, int] = {}
        source = ""
        
        # Step 1: Try brand website scraping
        if not a.off_only and source_url and source_url.startswith("http"):
            print(f"  {code:>8}  {brand:20}  scraping {source_url[:50]}...", end="")
            html = fetch_page(source_url)
            if html:
                dims = scrape_brand_page(source_url, html, brand)
                if dims:
                    source = "website"
                    print(f"  → {dims}")
                else:
                    print("  → no dims on page")
            else:
                print("  → fetch failed")
            time.sleep(DELAY)
        
        # Step 2: Try Open Food Facts (for real UPCs)
        if not dims and len(upc) >= 12:
            clean = "".join(c for c in upc if c.isdigit())
            if clean:
                print(f"  {code:>8}  {brand:20}  OFF lookup {clean}...", end="")
                data = fetch_off(clean)
                if data:
                    dims = extract_off_dims(data)
                    if dims:
                        source = "OFF"
                        print(f"  → {dims}")
                    else:
                        print("  → no dims")
                else:
                    print("  → not found")
                time.sleep(DELAY)
        
        if not dims:
            skipped += 1
            continue
        
        # Build UPDATE
        updates = []
        params_list = []
        for key, val in dims.items():
            if key == "weight_g" and (a.force or val != cur_wt):
                updates.append("weight_g = ?")
                params_list.append(val)
            elif key in ("width_mm", "height_mm", "depth_mm"):
                updates.append(f"{key} = ?")
                params_list.append(val)
        
        if not updates:
            skipped += 1
            continue
        
        updates.append("verified = 1")
        params_list.append(pid)
        
        if not a.dry_run:
            con.execute(f"UPDATE product SET {', '.join(updates)} WHERE id = ?", params_list)
            con.commit()
        
        changed = [u.split(" =")[0] for u in updates if u != "verified = 1"]
        print(f"    ✓ {', '.join(changed)} (source: {source})")
        updated += 1
    
    con.close()
    
    print(f"\nDone: {updated} updated, {skipped} skipped")
    return 0


if __name__ == "__main__":
    sys.exit(main())