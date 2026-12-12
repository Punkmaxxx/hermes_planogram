# ruff: noqa
#!/usr/bin/env python3
"""Fetch pack shots from a brand storefront for rows with no sprite.

The product's own image sits inside .product-detail-image; related-item
thumbnails use .full-width and are skipped.

Report only unless --apply.
"""
from __future__ import annotations

import argparse
import re
import sqlite3
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from site_gtin import PRODUCT, fetch, open_db, resolve, score  # noqa: E402
from planogram.upc import parse  # noqa: E402

UA = "planogram-sprite-audit/1.0"
SPRITES = ROOT / "web" / "sprites"
DETAIL = re.compile(r'product-detail-image[^>]*>\s*<img[^>]+src="([^"]+)"', re.I | re.S)
EXT = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}


def shrink(blob, box=400):
    from io import BytesIO

    from PIL import Image

    img = Image.open(BytesIO(blob)).convert("RGB")
    img.thumbnail((box, box), Image.LANCZOS)
    out = BytesIO()
    img.save(out, "WEBP", quality=88)
    return out.getvalue()


def download(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read(), (r.headers.get("Content-Type") or "").split(";")[0].strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db")
    ap.add_argument("--brand", required=True)
    ap.add_argument("--index-url", required=True)
    ap.add_argument("--base", required=True, help="site root, e.g. https://example.com")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    con = open_db(args.db)
    table, cols, upc_c, code_c, name_c, brand_c = resolve(con)
    rows = con.execute(
        f"select p.{code_c}, p.{name_c}, p.{upc_c} from {table} p where p.{brand_c} like ? order by p.{code_c}",
        (args.brand + "%",),
    ).fetchall()
    rows = [(c, n, u) for c, n, u in rows if not any(SPRITES.glob(f"{c}.*"))]
    if args.limit:
        rows = rows[: args.limit]
    print(f"{len(rows)} {args.brand} row(s) with no sprite")
    if not rows:
        return

    index = fetch(args.index_url)
    if not index:
        return
    urls, slugs = {}, []
    for href in re.findall(r'href="([^"#]+)"', index):
        m = PRODUCT.search(href)
        if not m:
            continue
        u = href.split("?")[0]
        if u.startswith("/"):
            u = args.base + u
        urls.setdefault(m.group(2), u)
        slugs.append((u, m.group(1).replace("-", " ")))
        parsed = parse(m.group(2))
        if parsed and parsed.valid:
            urls.setdefault(parsed.value, u)
    print(f"{len(urls)} product URL(s) on the index")

    got = miss = 0
    for code, name, upc in rows:
        page = urls.get(upc) if upc else None
        if not page:
            best = sorted(((score(name, slug), u) for u, slug in slugs), key=lambda t: -t[0])
            page = best[0][1] if best and best[0][0] >= 0.62 else None
        if not page:
            print(f"{code}  {name}\n   not on the index")
            miss += 1
            continue
        html = fetch(page)
        m = DETAIL.search(html or "")
        if not m:
            print(f"{code}  {name}\n   no pack shot in markup")
            miss += 1
            continue
        try:
            blob, ctype = download(urllib.parse.urljoin(page, m.group(1)))
        except (urllib.error.HTTPError, ValueError) as e:
            print(f"{code}  {name}\n   image fetch failed: {e}")
            miss += 1
            continue
        if not ctype.startswith("image/") or len(blob) < 2000:
            print(f"{code}  {name}\n   unusable ({ctype}, {len(blob)} bytes)")
            miss += 1
            continue
        small = shrink(blob)
        print(f"{code}  {name}\n   {len(blob)} -> {len(small)} bytes webp")
        if args.apply:
            (SPRITES / f"{code}.webp").write_bytes(small)
        got += 1

    print(f"\n{got} fetchable, {miss} not" + ("" if args.apply else " - rerun with --apply"))


if __name__ == "__main__":
    main()
