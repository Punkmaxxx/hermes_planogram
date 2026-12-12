# ruff: noqa
#!/usr/bin/env python3
"""OFF facet pass: one paginated fetch per brand, then local matching.
No per-item search calls, so no 503 storms. Read-only."""
from __future__ import annotations

import json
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
BASE = ("https://world.openfoodfacts.org/api/v2/search?brands_tags={slug}"
        "&fields=code,product_name,brands,url&page_size=200&page={page}")
TOKEN = re.compile(r"[a-z0-9]+")
BRACKETS = re.compile(r"\[[^\]]*\]")
SUSPECT = {"PCF019", "PCF022"}  # have 8-digit codes; check anyway

SLUGS = {
    "Bob's Red Mill": "bob-s-red-mill", "Field Day": "field-day",
    "Native Forest": "native-forest",
    "Patagonia Provisions": "patagonia-provisions",
    "Woodstock": "woodstock", "Everyone": "everyone",
    "Every Man Jack": "every-man-jack", "Humble Brands": "humble-brands",
    "Emerald Cove": "emerald-cove", "Ocean's Halo": "oceans-halo",
}


def norm(s: str) -> str:
    return " ".join(TOKEN.findall((s or "").lower().replace("&", " and ")))


def fetch(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def facet(slug: str) -> list[dict]:
    got: list[dict] = []
    for page in range(1, 4):
        try:
            data = fetch(BASE.format(slug=slug, page=page))
        except Exception as exc:  # noqa: BLE001
            print(f"  [facet {slug} p{page}] ERROR {exc}", flush=True)
            return got
        prods = data.get("products", [])
        got += prods
        if len(prods) < 200:
            break
        time.sleep(2)
    return got


con = sqlite3.connect(ROOT / "planogram.db")
con.row_factory = sqlite3.Row
rows = [dict(r) for r in con.execute(
    "SELECT code, brand, description, upc FROM product ORDER BY code")
    if not r["upc"] or r["code"] in SUSPECT]
print(f"{len(rows)} rows in scope\n", flush=True)

by_brand: dict[str, list[dict]] = {}
for r in rows:
    by_brand.setdefault(r["brand"], []).append(r)

for brand, items in sorted(by_brand.items()):
    slug = SLUGS.get(brand, "")
    if not slug:
        print(f"[{brand}] no OFF facet slug mapped — skip", flush=True)
        continue
    prods = facet(slug)
    print(f"[{brand}] facet: {len(prods)} OFF products", flush=True)
    for r in items:
        want = norm(BRACKETS.sub(" ", r["description"]).replace("_", " "))
        best = []
        for p in prods:
            raw = (p.get("code") or "").strip()
            if not raw.isdigit():
                continue
            parsed = parse(raw)
            if parsed is None:
                continue
            s = SequenceMatcher(None, want, norm(p.get("product_name"))).ratio()
            best.append((s, parsed.value, (p.get("product_name") or "")[:60],
                         p.get("url", "")))
        best.sort(reverse=True)
        print(f"  [{r['code']}] {r['description'][:52]}", flush=True)
        for s, gtin, name, url in best[:3]:
            if s >= 0.45:
                print(f"      {gtin}  score={s:.2f}  {name!r}", flush=True)
                print(f"             {url}", flush=True)
        if not best or best[0][0] < 0.45:
            print("      (no candidate >= 0.45)", flush=True)
print("\n(read-only; nothing was written)")
