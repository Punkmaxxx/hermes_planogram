# ruff: noqa
#!/usr/bin/env python3
"""Scrape Field Day product pages for actual dimensions.

Field Day product pages often list package dimensions in the HTML.
This tool reads the product URLs from data/sprites/sources.csv and
scrapes each page for dimension data.

Usage:
    python tools/fetch_field_day_dims.py
    python tools/fetch_field_day_dims.py --dry-run
"""

from __future__ import annotations

import csv
import re
import sqlite3
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "planogram.db"
SOURCES = ROOT / "data/sprites/sources.csv"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
DELAY = 2.0


def get(url: str) -> str | None:
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.read().decode("utf-8", "replace")
    except Exception as e:
        return None


def extract_dims(html: str) -> dict[str, int]:
    """Extract product dimensions from Field Day product page HTML."""
    dims = {}
    
    # Field Day uses a structured product info table
    # Look for patterns like "15 oz" or "15 oz (425g)"
    weight_match = re.search(r'(\d+(?:\.\d+)?)\s*(?:oz|OZ|ounce)\s*(?:\((\d+)\s*g\))?', html)
    if weight_match:
        grams = weight_match.group(2)
        if grams:
            dims["weight_g"] = int(grams)
        else:
            oz = float(weight_match.group(1))
            dims["weight_g"] = int(oz * 28.3495)
    
    # Look for dimensions in product specs
    # Pattern: "Width: 2.75 in" or "2.75 x 4.5 x 6.75 in"
    size_match = re.search(r'(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*(?:in|inch|inches)', html, re.I)
    if size_match:
        # Convert inches to mm
        dims["width_mm"] = int(float(size_match.group(1)) * 25.4)
        dims["height_mm"] = int(float(size_match.group(2)) * 25.4)
        dims["depth_mm"] = int(float(size_match.group(3)) * 25.4)
    
    # Look for individual dimension labels
    for label, key in [("Width", "width_mm"), ("Height", "height_mm"), ("Depth", "depth_mm"), ("Length", "depth_mm")]:
        m = re.search(rf'{label}[:\s]*(\d+(?:\.\d+)?)\s*(?:in|inch|inches|")', html, re.I)
        if m and key not in dims:
            dims[key] = int(float(m.group(1)) * 25.4)
    
    # Also look for JSON-LD structured data
    jd = re.search(r'<script[^>]+type="application/ld\+json"[^>]*>(.*?)</script>', html, re.S)
    if jd:
        import json
        try:
            data = json.loads(jd.group(1))
            if isinstance(data, dict):
                # Some sites use depth/width/height in the JSON
                for ld_key, dim_key in [("depth", "depth_mm"), ("width", "width_mm"), ("height", "height_mm")]:
                    val = data.get(ld_key) or data.get(ld_key, {}).get("value")
                    if val and float(val) > 0:
                        unit = data.get(ld_key, {}).get("unitCode") or ""
                        if "MM" in unit or "mm" in unit.lower():
                            dims[dim_key] = int(float(val))
                        elif "INH" in unit or "in" in unit.lower() or "inch" in unit.lower():
                            dims[dim_key] = int(float(val) * 25.4)
        except (json.JSONDecodeError, TypeError):
            pass
    
    return dims


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--limit", type=int, default=50)
    a = ap.parse_args()
    
    # Read Field Day product URLs from sources.csv
    fd_urls: list[tuple[str, str]] = []
    with SOURCES.open(newline="") as f:
        for row in csv.DictReader(f):
            code = row.get("code", "")
            url = row.get("url", "")
            if code.startswith("FD") and url and "fielddayproducts" in url:
                fd_urls.append((code, url))
    
    print(f"Found {len(fd_urls)} Field Day product URLs")
    
    con = sqlite3.connect(DB)
    
    found = 0
    for i, (code, url) in enumerate(fd_urls[:a.limit]):
        print(f"  [{i+1}/{min(len(fd_urls), a.limit)}] {code}  {url[:60]}...", end="")
        
        html = get(url)
        if html is None:
            print("  → fetch failed")
            continue
        
        dims = extract_dims(html)
        if not dims:
            print("  → no dims found")
            time.sleep(DELAY)
            continue
        
        print(f"  → {dims}")
        
        if a.dry_run:
            time.sleep(DELAY)
            continue
        
        # Update database
        updates = []
        params = []
        for key, val in dims.items():
            if key == "weight_g":
                updates.append("weight_g = ?")
                params.append(val)
            elif key == "width_mm":
                updates.append("width_mm = ?")
                params.append(val)
            elif key == "height_mm":
                updates.append("height_mm = ?")
                params.append(val)
            elif key == "depth_mm":
                updates.append("depth_mm = ?")
                params.append(val)
        
        if updates:
            updates.append("verified = 1")
            params.append(code)
            sql = f"UPDATE product SET {', '.join(updates)} WHERE code = ?"
            con.execute(sql, params)
            con.commit()
            found += 1
        
        time.sleep(DELAY)
    
    con.close()
    print(f"\nUpdated {found} products")


main()