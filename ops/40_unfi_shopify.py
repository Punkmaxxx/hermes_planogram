# ruff: noqa
#!/usr/bin/env python3
"""Track B v2: provisions.coop is Shopify. Discovery via search/suggest.json,
barcodes via products/<handle>.json, validated through upc.parse. Read-only."""
from __future__ import annotations

import json
import re
import sqlite3
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from planogram.upc import parse  # noqa: E402

UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126 Safari/537.36")
BASE = "https://citymarket.provisions.coop"
UNFI = re.compile(r"UNFI-CARLISLE\s*#(\d+)", re.I)


def fetch_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


con = sqlite3.connect(ROOT / "planogram.db")
con.row_factory = sqlite3.Row
numbered: dict[str, dict] = {}
for r in con.execute(
    "SELECT code, brand, description FROM product"
    " WHERE (upc IS NULL OR upc = '') ORDER BY code"
):
    m = UNFI.search(r["description"] or "")
    if m:
        numbered.setdefault(m.group(1), dict(r))
print(f"{len(numbered)} UNFI numbers to look up\n", flush=True)

for num, r in sorted(numbered.items()):
    print(f"[{r['code']}] UNFI #{num}  {r['description'][:44]}", flush=True)
    try:
        sug = fetch_json(f"{BASE}/search/suggest.json?"
                         f"q={urllib.parse.quote(num)}&resources[type]=product")
        items = sug.get("resources", {}).get("results", {}).get("products", [])
    except Exception as exc:  # noqa: BLE001
        print(f"    SUGGEST FAIL: {exc}", flush=True)
        time.sleep(1.5)
        continue
    if not items:
        print("    (no suggest hits)", flush=True)
        continue
    for item in items[:2]:
        handle = item.get("handle", "")
        try:
            data = fetch_json(f"{BASE}/products/{handle}.json")
        except Exception as exc:  # noqa: BLE001
            print(f"    PRODUCT FAIL {handle}: {exc}", flush=True)
            continue
        prod = data.get("product", {})
        title = (prod.get("title") or "")[:56]
        for v in prod.get("variants", []):
            sku = (v.get("sku") or "").strip()
            bar = (v.get("barcode") or "").strip()
            if not bar:
                continue
            p = parse(bar)
            mark = ""
            if p:
                mark = "  <== SKU MATCH" if sku == num else ""
                print(f"    {p.value}  sku={sku}  title={title!r}{mark}",
                      flush=True)
            else:
                print(f"    {bar} INVALID  sku={sku}  title={title!r}", flush=True)
        time.sleep(1.5)
    time.sleep(1.5)

print("\n(read-only; nothing was written)")
