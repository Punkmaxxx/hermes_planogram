# ruff: noqa
#!/usr/bin/env python3
"""Classify the fabricated-UPC rows: duplicate, resolvable, or unresolved."""
from __future__ import annotations

import importlib.util
import json
import sqlite3
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("w", ROOT / "tools" / "woodstock.py")
w = importlib.util.module_from_spec(spec)
sys.argv = ["w"]
spec.loader.exec_module(w)

OFF = "https://world.openfoodfacts.org/api/v2/search"
UA = {"User-Agent": "planogram/0.5 (personal use)"}


def off_search(name: str) -> list[dict]:
    query = urllib.parse.urlencode({
        "brands_tags": "woodstock",
        "search_terms": name,
        "fields": "code,product_name,quantity",
        "page_size": "10",
    })
    req = urllib.request.Request(f"{OFF}?{query}", headers=UA)
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r).get("products", [])
        except Exception:  # noqa: BLE001
            time.sleep(2 + attempt * 3)
    return []


index = {w.base(n): (slug, gtin) for slug, gtin, n in w.parse_index(w.load_index())}
con = sqlite3.connect(ROOT / "planogram.db")
rows = [
    (code, desc or "")
    for code, desc in con.execute("SELECT code, description FROM product WHERE brand='Woodstock'")
    if code[1:].isdigit() and 3 <= int(code[1:]) <= 88
]
rows.sort(key=lambda r: int(r[0][1:]))
print(f"{len(rows)} rows in W03-W88")

out = ["code,description,verdict,detail"]
for code, desc in rows:
    hit = index.get(w.base(desc))
    if hit:
        out.append(f'"{code}","{desc}","duplicate","{hit[1]} / {hit[0]}"')
        print(f"  {code}: duplicate of {hit[0]}")
        continue
    found = []
    for p in off_search(desc):
        if w.base(p.get("product_name") or "") == w.base(desc):
            found.append(p)
    if found:
        out.append(f'"{code}","{desc}","resolved","{found[0]["code"]}"')
        print(f"  {code}: OFF {found[0]['code']}")
    else:
        out.append(f'"{code}","{desc}","unresolved",""')
        print(f"  {code}: unresolved")
    time.sleep(1.1)

(ROOT / "data" / "w03_resolution.csv").write_text("\n".join(out) + "\n")
print("\nwritten to data/w03_resolution.csv")