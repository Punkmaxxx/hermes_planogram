# ruff: noqa
#!/usr/bin/env python3
"""Name-search pass on the provisions Shopify API for rows still blank
(no UNFI number in the description). Reports vendor+barcode candidates.
Read-only."""
from __future__ import annotations

import json
import re
import sqlite3
import sys
import time
import urllib.parse
import urllib.request
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from planogram.upc import parse  # noqa: E402

UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126 Safari/537.36")
BASE = "https://citymarket.provisions.coop"
BRACKETS = re.compile(r"\[[^\]]*\]")
CASE = re.compile(r"\b\d+\s*/\s*[\d.]+\s*(oz|fl oz|lb)\b", re.I)
SIZE = re.compile(r"_?\d+(?:\.\d+)?\s*(?:oz|fl oz|lb)\b", re.I)
TOKEN = re.compile(r"[a-z0-9]+")


def norm(s: str) -> str:
    return " ".join(TOKEN.findall((s or "").lower().replace("&", " and ")))


def fetch_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


con = sqlite3.connect(ROOT / "planogram.db")
con.row_factory = sqlite3.Row
rows = [dict(r) for r in con.execute(
    "SELECT code, brand, description FROM product"
    " WHERE (upc IS NULL OR upc = '') ORDER BY code")]
print(f"{len(rows)} rows still blank\n", flush=True)

for r in rows:
    desc = BRACKETS.sub(" ", r["description"]).replace("_", " ")
    desc = CASE.sub(" ", desc)
    desc = SIZE.sub(" ", desc)
    q = urllib.parse.quote(" ".join(desc.split())[:60])
    print(f"[{r['code']}] {r['brand']} | {desc[:52]}", flush=True)
    try:
        sug = fetch_json(f"{BASE}/search/suggest.json?q={q}"
                         "&resources[type]=product")
        items = sug.get("resources", {}).get("results", {}).get("products", [])
    except Exception as exc:  # noqa: BLE001
        print(f"    SUGGEST FAIL: {exc}", flush=True)
        time.sleep(1.5)
        continue
    hits = 0
    for item in items[:3]:
        handle = item.get("handle", "")
        try:
            data = fetch_json(f"{BASE}/products/{handle}.json")
        except Exception as exc:  # noqa: BLE001
            print(f"    PRODUCT FAIL {handle}: {exc}", flush=True)
            continue
        prod = data.get("product", {})
        vendor = (prod.get("vendor") or "").strip()
        title = (prod.get("title") or "").strip()
        s = SequenceMatcher(None, norm(r["description"]), norm(title)).ratio()
        brand_ok = bool(TOKEN.findall(norm(vendor))) and (
            set(norm(r["brand"]).split()) & set(norm(vendor).split()))
        if s >= 0.5 and brand_ok:
            for v in prod.get("variants", []):
                bar = (v.get("barcode") or "").strip()
                if bar.isdigit():
                    p = parse(bar)
                    if p:
                        print(f"    {p.value}  vendor={vendor!r} "
                              f"title={title[:52]!r} score={s:.2f}", flush=True)
                        hits += 1
        time.sleep(1.5)
    if not hits:
        print("    (no vendor+title-matched barcode)", flush=True)
    time.sleep(1.5)

print("\n(read-only; nothing was written)")
