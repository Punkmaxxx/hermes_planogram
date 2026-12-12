# ruff: noqa
#!/usr/bin/env python3
"""Fetch product dimensions from Walmart via ReefAPI.

ReefAPI provides access to Walmart product data including package dimensions
and weight. Free tier: 1,000 credits, no card required at reefapi.com/signup.

The product_detail endpoint returns a 'specifications' array that often includes
'Assembled Product Dimensions (L x W x H)' and 'Assembled product weight'.

Usage:
    export REEFAPI_KEY=ak_live_xxxx
    python tools/fetch_walmart_dims.py
    python tools/fetch_walmart_dims.py --brand "Field Day"
    python tools/fetch_walmart_dims.py --limit 20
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
UA = "PlanogramWalmartFetcher/1.0"
DELAY = 1.5

DIM_RE = re.compile(
    r'(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*x\s*(\d+(?:\.\d+)?)\s*(?:inches|inch|in)',
    re.I
)
WT_RE = re.compile(r'(\d+(?:\.\d+)?)\s*(pounds?|lbs?|lb|ounces?|oz)', re.I)


def api_call(endpoint: str, payload: dict, api_key: str) -> dict | None:
    url = f"https://api.reefapi.com/walmart/v1/{endpoint}"
    body = json.dumps(payload).encode()
    try:
        req = urllib.request.Request(url, data=body, headers={
            "x-api-key": api_key, "Content-Type": "application/json", "User-Agent": UA,
        })
        with urllib.request.urlopen(req, timeout=25) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        return None
    except Exception as e:
        print(f"    error: {e}", file=sys.stderr)
        return None


def search_product(query: str, api_key: str) -> dict | None:
    data = api_call("search", {"query": query, "max_results": 3}, api_key)
    if data and data.get("ok"):
        results = data.get("data", {}).get("results", [])
        if results:
            return results[0]
    return None


def product_detail(item_id: str, api_key: str) -> dict | None:
    data = api_call("product_detail", {"item_id": item_id}, api_key)
    if data and data.get("ok"):
        return data.get("data", {}).get("product", data.get("data"))
    return None


def parse_dims(text: str) -> tuple[int, int, int] | None:
    m = DIM_RE.search(text)
    if m:
        return (int(float(m.group(1)) * 25.4), int(float(m.group(2)) * 25.4), int(float(m.group(3)) * 25.4))
    return None


def parse_weight(text: str) -> int | None:
    m = WT_RE.search(text)
    if m:
        val = float(m.group(1))
        unit = m.group(2).lower()
        if unit in ('pound', 'lb', 'pounds', 'lbs'):
            return int(val * 453.592)
        elif unit in ('ounce', 'oz', 'ounces'):
            return int(val * 28.3495)
    return None


def extract_dims(product: dict) -> dict[str, int]:
    dims = {}
    specs = product.get("specifications", [])
    for spec in specs:
        name = str(spec.get("name", "")).lower()
        val = str(spec.get("value", ""))
        combined = f"{name} {val}"

        if "dimension" in combined and "width_mm" not in dims:
            parsed = parse_dims(combined)
            if parsed:
                dims["width_mm"], dims["height_mm"], dims["depth_mm"] = parsed

        if "weight" in combined and "weight_g" not in dims:
            wt = parse_weight(combined)
            if wt:
                dims["weight_g"] = wt

    for field in ("weight",):
        val = product.get(field, "")
        if val and "weight_g" not in dims:
            wt = parse_weight(str(val))
            if wt:
                dims["weight_g"] = wt

    return dims


def is_reasonable(w: int, h: int, d: int) -> bool:
    if w <= 0 or h <= 0 or d <= 0: return False
    if w > 500 or h > 500 or d > 500: return False
    if w < 15 or h < 15 or d < 15: return False
    if max(w, h, d) / max(min(w, h, d), 1) > 10: return False
    return True


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--brand")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    api_key = os.environ.get("REEFAPI_KEY", "")
    if not api_key:
        print("Set REEFAPI_KEY environment variable")
        print("Get a free key at https://reefapi.com/signup (1,000 credits, no card)")
        return 1

    con = sqlite3.connect(DB)

    query = ("SELECT id, code, upc, brand, description, width_mm, height_mm, depth_mm, weight_g "
             "FROM product WHERE LENGTH(upc) >= 12 AND verified = 0")
    params = []
    if a.brand:
        query += " AND brand = ?"
        params.append(a.brand)
    query += " ORDER BY brand, code"

    products = con.execute(query, params).fetchall()
    if a.limit:
        products = products[:a.limit]

    searches = []
    for pid, code, upc, brand, desc, w, h, d, wt in products:
        words = [w for w in desc.split() if len(w) > 2][:4]
        search_q = f"{brand} {' '.join(words)}"
        searches.append((pid, code, upc, brand, w, h, d, wt, search_q))

    print(f"Processing {len(searches)} products via ReefAPI Walmart...\n")

    updated = 0
    not_found = 0
    credits_used = 0

    for pid, code, upc, brand, cur_w, cur_h, cur_d, cur_wt, search_q in searches:
        print(f"  {code:>8}  {brand:20}  searching...", end="")

        item = search_product(search_q, api_key)
        credits_used += 2
        if item is None:
            clean = "".join(c for c in upc if c.isdigit())
            if clean:
                time.sleep(DELAY)
                item = search_product(clean, api_key)
                credits_used += 2
                if item is None:
                    print("  not found")
                    not_found += 1
                    time.sleep(DELAY)
                    continue
            else:
                print("  not found")
                not_found += 1
                time.sleep(DELAY)
                continue

        item_id = item.get("item_id")
        print(f"  item={item_id}", end="")

        time.sleep(DELAY)
        product = product_detail(item_id, api_key)
        credits_used += 2
        if product is None:
            print("  no detail")
            not_found += 1
            time.sleep(DELAY)
            continue

        dims = extract_dims(product)
        if not dims:
            print("  no dims")
            not_found += 1
            time.sleep(DELAY)
            continue

        updates = []
        plist = []

        if 'width_mm' in dims and dims['width_mm'] != cur_w:
            if is_reasonable(dims['width_mm'], dims.get('height_mm', cur_h), dims.get('depth_mm', cur_d)):
                updates.append("width_mm = ?")
                plist.append(dims['width_mm'])
        if 'height_mm' in dims and dims['height_mm'] != cur_h:
            updates.append("height_mm = ?")
            plist.append(dims['height_mm'])
        if 'depth_mm' in dims and dims['depth_mm'] != cur_d:
            updates.append("depth_mm = ?")
            plist.append(dims['depth_mm'])
        if 'weight_g' in dims and dims['weight_g'] != cur_wt:
            updates.append("weight_g = ?")
            plist.append(dims['weight_g'])

        if not updates:
            print("  unchanged")
            not_found += 1
            time.sleep(DELAY)
            continue

        updates.append("verified = 1")
        plist.append(pid)

        if not a.dry_run:
            con.execute(f"UPDATE product SET {', '.join(updates)} WHERE id = ?", plist)
            con.commit()

        ds = f" {dims.get('width_mm','?')}x{dims.get('height_mm','?')}x{dims.get('depth_mm','?')}mm" if 'width_mm' in dims else ""
        ws = f" {dims.get('weight_g','?')}g" if 'weight_g' in dims else ""
        print(f"  UPDATED{ds}{ws}")
        updated += 1

        time.sleep(DELAY)

        if credits_used >= 900:
            print(f"\n  Stopping at {credits_used} credits (reserving 100)")
            break

    con.close()
    print(f"\nDone: {updated} updated, {not_found} not found, ~{credits_used} credits used")
    return 0


if __name__ == "__main__":
    sys.exit(main())