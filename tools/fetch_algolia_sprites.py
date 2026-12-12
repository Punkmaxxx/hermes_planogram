# ruff: noqa
#!/usr/bin/env python3
"""Fetch Bob's Red Mill pack shots from the site's Algolia index.

The storefront's own search index ('brm') carries a Product_Image array per
product record whose first element is the front pack shot, so no page scrape
is needed. Catalogue rows are matched to hit titles by token overlap, greedily
and one hit per row.

Report only unless --apply.
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fetch_brand_sprites import download, shrink  # noqa: E402
from site_gtin import open_db  # noqa: E402

UA = "planogram-sprite-audit/1.0"
SPRITES = ROOT / "web" / "sprites"
APP_ID = "2I70S5GAZ3"
API_KEY = "6d4cb2aef07019e9c0aac6f1d8841294"
ENDPOINT = f"https://{APP_ID}-dsn.algolia.net/1/indexes/brm/query"
HEADERS = {
    "X-Algolia-Application-Id": APP_ID,
    "X-Algolia-API-Key": API_KEY,
    "Content-Type": "application/json",
    "User-Agent": UA,
}
STOP = {"the", "and", "of", "a", "an", "with", "oz", "lb", "lbs", "g", "pack", "pk"}
PLACEHOLDER_BYTES = 3124


def algolia(page: int, per: int = 1000) -> dict:
    body = json.dumps(
        {
            "query": "",
            "hitsPerPage": per,
            "page": page,
            "filters": "type:products",
            "attributesToRetrieve": ["title", "Product_Image", "Featured_Image"],
        }
    ).encode()
    req = urllib.request.Request(ENDPOINT, data=body, headers=HEADERS, method="POST")
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def norm(s: str) -> str:
    s = s.lower().replace("&", " and ").replace("'", "").replace("\u2019", "")
    s = re.sub(r"\bgf\b", "gluten free", s)
    s = re.sub(r"(?<=\d)(?=[a-z])|(?<=[a-z])(?=\d)", " ", s)
    return " ".join(re.sub(r"[^a-z0-9]+", " ", s).split())


def toks(s: str) -> set[str]:
    return {t for t in norm(s).split() if t not in STOP}


def score(desc: str, title: str) -> float:
    d, t = toks(desc), toks(title)
    if not d or not t:
        return 0.0
    pen = 0.9 if (("organic" in d) != ("organic" in t)) else 1.0
    if t <= d:
        return pen
    return pen * max(len(d & t) / len(d), difflib.SequenceMatcher(None, norm(desc), norm(title)).ratio() * 0.95)


def art(hit: dict) -> str | None:
    imgs = hit.get("Product_Image") or []
    if isinstance(imgs, str):
        imgs = [imgs]
    for u in imgs:
        if isinstance(u, str) and u.startswith("http"):
            return u
    f = hit.get("Featured_Image")
    return f if isinstance(f, str) and f.startswith("http") else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--db")
    ap.add_argument("--brand", default="Bob's Red Mill")
    ap.add_argument("--min-score", type=float, default=0.6)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--dump-titles", action="store_true")
    args = ap.parse_args()

    con = open_db(args.db)
    table = "product"
    cols = {r[1] for r in con.execute(f"pragma table_info({table})")}
    for c in ("code", "description", "upc", "brand"):
        assert c in cols, f"missing column {c}"
    have = {p.stem for p in SPRITES.glob("*.webp")}
    rows = [
        (c, d)
        for c, d in con.execute(
            f"select code, description from {table} where brand = ? order by code", (args.brand,)
        )
        if c not in have
    ]
    print(f"brand={args.brand}  rows without art: {len(rows)}")

    hits, page = [], 0
    while True:
        data = algolia(page)
        hits.extend(data.get("hits", []))
        nb = data.get("nbPages", 1)
        print(f"  index page {page + 1}/{nb}: +{len(data.get('hits', []))} (total {len(hits)})")
        page += 1
        if page >= nb or page >= 6:
            break
    hits = [h for h in hits if art(h) and h.get("title")]
    print(f"  usable product hits: {len(hits)}")

    if args.dump_titles:
        for h in hits:
            print("  ", h["title"])
        return 0

    pairs = []
    for code, desc in rows:
        for h in hits:
            s = score(desc, h["title"])
            if s >= args.min_score:
                pairs.append((s, code, desc, h["title"], art(h)))
    pairs.sort(reverse=True)

    taken_rows, taken_hits, chosen = set(), set(), []
    for s, code, desc, title, url in pairs:
        if code in taken_rows or title in taken_hits:
            continue
        taken_rows.add(code)
        taken_hits.add(title)
        chosen.append((s, code, desc, title, url))
    chosen.sort(key=lambda x: x[1])
    if args.limit:
        chosen = chosen[: args.limit]

    got = miss = 0
    for s, code, desc, title, url in chosen:
        print(f"\n{code}  {desc}\n   {s:.2f}  {title}\n   {url}")
        if not args.apply:
            continue
        try:
            blob, ctype = download(url)
        except Exception as e:
            print(f"   fetch failed: {e}")
            miss += 1
            continue
        if not ctype.startswith("image/") or len(blob) < 2000 or len(blob) == PLACEHOLDER_BYTES:
            print(f"   unusable ({ctype}, {len(blob)} bytes)")
            miss += 1
            continue
        small = shrink(blob)
        (SPRITES / f"{code}.webp").write_bytes(small)
        print(f"   {len(blob)} -> {len(small)} bytes webp")
        got += 1

    for code, desc in rows:
        if code not in taken_rows:
            print(f"  unmatched: {code}  {desc}")
    print(f"\n{len(chosen)} matched, {got} written, {miss} failed, {len(rows) - len(taken_rows)} unmatched")
    if not args.apply:
        print("rerun with --apply")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
