# ruff: noqa
#!/usr/bin/env python3
"""Fetch real package weights from USDA FoodData Central API.

The USDA Global Branded Food Products Database (part of FoodData Central)
contains package weights for branded food products submitted through GS1 GDSN.
This data is free and publicly accessible.

The API returns a 'packageWeight' field (e.g. '15 oz/425 g') for many products.
This tool parses those weights and updates the database.

Usage:
    python tools/fetch_usda_weights.py                    # all unverified with 12-digit UPCs
    python tools/fetch_usda_weights.py --limit 100        # first 100
    python tools/fetch_usda_weights.py --brand "Field Day"
    python tools/fetch_usda_weights.py --dry-run          # report only
    python tools/fetch_usda_weights.py --api-key YOUR_KEY  # use your own USDA API key
"""

from __future__ import annotations

import json
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.request
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "planogram.db"
UA = "PlanogramUSDAFetcher/1.0 (personal use)"
DELAY = 0.5  # USDA rate limit is generous with DEMO_KEY
DEMO_KEY = "DEMO_KEY"

# Parse package weight strings like "15 oz/425 g" or "16 oz (1 lb) 454 g"
PACKAGE_WEIGHT_RE = re.compile(
    r'(?:(\d+(?:\.\d+)?)\s*(?:oz|ounce))?\s*(?:/|\()?\s*(?:(\d+(?:\.\d+)?)\s*g(?:rams)?)?',
    re.I
)

# Also try to find weight in the full text
GRAM_RE = re.compile(r'(\d+(?:\.\d+)?)\s*g(?:rams)?\b', re.I)
OZ_RE = re.compile(r'(\d+(?:\.\d+)?)\s*(?:oz|ounce)', re.I)


def parse_package_weight(pw: str) -> int | None:
    """Extract grams from a package weight string."""
    if not pw:
        return None
    
    # Try to find grams directly
    gram_match = GRAM_RE.search(pw)
    if gram_match:
        return int(float(gram_match.group(1)))
    
    # Try to find ounces and convert
    oz_match = OZ_RE.search(pw)
    if oz_match:
        return int(float(oz_match.group(1)) * 28.3495)
    
    return None


def fetch_by_upc(upc: str, api_key: str = DEMO_KEY) -> dict | None:
    """Query USDA FoodData Central for a product by UPC."""
    # First try exact GTIN/UPC search
    params = urllib.parse.urlencode({
        "api_key": api_key,
        "query": upc,
        "dataType": "Branded",
        "pageSize": 5,
        "requireAllWords": "true",
    })
    url = f"https://api.nal.usda.gov/fdc/v1/foods/search?{params}"
    
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read())
            foods = data.get("foods", [])
            for f in foods:
                if f.get("gtinUpc", "").strip() == upc:
                    return f
            # Return first result if no exact match
            return foods[0] if foods else None
    except urllib.error.HTTPError as e:
        if e.code == 429:
            print("    rate limited", file=sys.stderr)
        elif e.code == 404:
            return None
        else:
            print(f"    HTTP {e.code}", file=sys.stderr)
        return None
    except Exception as e:
        print(f"    error: {e}", file=sys.stderr)
        return None


def main() -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--brand")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--api-key", default=DEMO_KEY)
    a = ap.parse_args()

    con = sqlite3.connect(DB)

    # Get unverified products with 12-digit UPCs
    query = ("SELECT id, code, upc, brand, weight_g, verified FROM product "
             "WHERE LENGTH(upc) >= 12 AND verified = 0")
    params = []
    if a.brand:
        query += " AND brand = ?"
        params.append(a.brand)
    query += " ORDER BY brand, code"

    products = con.execute(query, params).fetchall()
    if a.limit:
        products = products[:a.limit]

    print(f"Processing {len(products)} products via USDA FoodData Central...\n")

    updated = 0
    no_data = 0
    skipped = 0

    for pid, code, upc, brand, cur_wt, verified in products:
        clean = "".join(c for c in upc if c.isdigit())
        print(f"  {code:>8}  {brand:20}  UPC={clean}", end="")

        data = fetch_by_upc(clean, a.api_key)
        if data is None:
            print("  → not found")
            no_data += 1
            time.sleep(DELAY)
            continue

        package_weight = data.get("packageWeight", "")
        if not package_weight:
            print("  → no package weight")
            skipped += 1
            time.sleep(DELAY)
            continue

        grams = parse_package_weight(package_weight)
        if grams is None or grams <= 0:
            print(f"  → unparseable: '{package_weight}'")
            skipped += 1
            time.sleep(DELAY)
            continue

        if grams == cur_wt:
            print(f"  → weight matches ({grams}g)")
            skipped += 1
            time.sleep(DELAY)
            continue

        print(f"  → {grams}g (was {cur_wt}g)  [{package_weight}]")

        if not a.dry_run:
            con.execute("UPDATE product SET weight_g = ?, verified = 1 WHERE id = ?", (grams, pid))
            con.commit()
            updated += 1

        time.sleep(DELAY)

    con.close()

    print(f"\nDone: {updated} updated, {no_data} not found, {skipped} skipped")
    return 0


if __name__ == "__main__":
    sys.exit(main())