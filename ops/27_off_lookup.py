# ruff: noqa
#!/usr/bin/env python3
"""OFF lookup campaign, phase 1: query Open Food Facts for every blank-UPC
product, report validated GTIN candidates with source URLs. Read-only."""
from __future__ import annotations

import json
from pathlib import Path
from pathlib import Path
import re
import sqlite3
import sys
import time
import urllib.parse
import urllib.request
from difflib import SequenceMatcher

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from planogram.upc import parse  # noqa: E402

UA = "planogram-lookup/1.0 (personal inventory project)"
SEARCH = ("https://world.openfoodfacts.org/cgi/search.pl?"
          "search_terms={q}&search_simple=1&action=process&json=1"
          "&page_size=20&fields=code,product_name,brands,url")
BRACKETS = re.compile(r"\[[^\]]*\]")
TOKEN = re.compile(r"[a-z0-9]+")


def fetch(url: str, timeout: int = 20) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def norm(s: str) -> str:
    return " ".join(TOKEN.findall((s or "").lower().replace("&", " and ")))


def candidates(desc: str, brand: str) -> list[dict]:
    q = urllib.parse.quote(f"{brand} {BRACKETS.sub(' ', desc).replace('_', ' ')}")
    try:
        data = fetch(SEARCH.format(q=q))
    except Exception as exc:  # noqa: BLE001
        return [{"error": str(exc)}]
    out = []
    want_brand, want_name = norm(brand), norm(BRACKETS.sub(" ", desc))
    for p in data.get("products", []):
        raw = (p.get("code") or "").strip()
        if not raw.isdigit():
            continue
        parsed = parse(raw)
        if parsed is None:
            continue
        name = p.get("product_name") or ""
        brands = p.get("brands") or ""
        s_brand = SequenceMatcher(None, want_brand, norm(brands)).ratio()
        s_name = SequenceMatcher(None, want_name, norm(name)).ratio()
        score = 0.55 * s_name + 0.45 * s_brand
        out.append({"gtin": parsed.value, "name": name[:60], "brands": brands[:40],
                    "score": round(score, 2), "url": p.get("url", "")})
    return sorted(out, key=lambda c: -c["score"])[:4]


con = sqlite3.connect(ROOT / "planogram.db")
con.row_factory = sqlite3.Row
rows = con.execute(
    "SELECT code, brand, description FROM product"
    " WHERE upc IS NULL OR upc = '' ORDER BY code").fetchall()
print(f"{len(rows)} items to resolve\n")
for r in rows:
    desc = BRACKETS.sub(" ", r["description"]).replace("_", " ").strip()
    print(f"[{r['code']}] {r['brand']} | {desc[:56]}", flush=True)
    for c in candidates(desc, r["brand"]):
        if "error" in c:
            print(f"    ERROR: {c['error']}", flush=True)
            continue
        print(f"    {c['gtin']}  score={c['score']}  {c['brands']!r} | {c['name']!r}",
              flush=True)
        print(f"           {c['url']}", flush=True)
    time.sleep(1.5)
print("\n(read-only; nothing was written)")
