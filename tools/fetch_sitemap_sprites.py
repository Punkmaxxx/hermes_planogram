# ruff: noqa
#!/usr/bin/env python3
"""Fetch sprites by matching sitemap product URLs to catalogue rows.

For brand sites that list product URLs in sitemap.xml but expose no
storefront JSON. Slugs are matched to descriptions, then the page's
og:image is downloaded and downscaled. Report only unless --apply.
"""
from __future__ import annotations

import argparse
import html
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fetch_brand_sprites import download, shrink  # noqa: E402
from site_gtin import fetch, open_db, resolve, score  # noqa: E402

SPRITES = ROOT / "web" / "sprites"
OG = re.compile(r'og:image"[^>]*content="([^"]+)"', re.I)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db")
    ap.add_argument("--brand", required=True)
    ap.add_argument("--sitemap", required=True)
    ap.add_argument("--min", type=float, default=0.62)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    con = open_db(args.db)
    table, cols, upc_c, code_c, name_c, brand_c = resolve(con)
    rows = [
        (c, n)
        for c, n in con.execute(
            f"select p.{code_c}, p.{name_c} from {table} p where p.{brand_c} like ?",
            (args.brand + "%",),
        )
        if not any(SPRITES.glob(f"{c}.*"))
    ]
    if args.limit:
        rows = rows[: args.limit]
    print(f"{len(rows)} {args.brand} row(s) with no sprite")
    if not rows:
        return

    def expand(xml, depth=1):
        locs = re.findall(r"<loc>([^<]+)</loc>", xml)
        if depth and locs and all(".xml" in l for l in locs):
            out = []
            for l in locs:
                sub = fetch(l)
                if sub:
                    out += expand(sub, depth - 1)
            return out
        return locs

    sm = fetch(args.sitemap) or ""
    urls = []
    for loc in expand(sm):
        parts = [x for x in urllib.parse.urlsplit(loc).path.split("/") if x]
        if len(parts) >= 2:
            urls.append((loc, parts[-1].replace("-", " ")))
    print(f"{len(urls)} product URL(s) in the sitemap")

    used, picks = set(), []
    for code, name in rows:
        best = sorted(
            ((score(name, n), u) for u, n in urls if u not in used), key=lambda t: -t[0]
        )
        if best and best[0][0] >= args.min:
            s, u = best[0]
            used.add(u)
            picks.append((code, name, u, s))
            print(f"{code}  {name}\n   {s:.2f}  {u}")
        else:
            print(f"{code}  {name}\n   no candidate")

    if not args.apply:
        print(f"\nreport only - {len(picks)} ready; rerun with --apply")
        return
    got = 0
    for code, name, url, _ in picks:
        page = fetch(url)
        m = OG.search(page or "")
        if not m:
            print(f"{code}  no og:image")
            continue
        try:
            blob, ctype = download(html.unescape(m.group(1)))
        except (urllib.error.HTTPError, ValueError) as e:
            print(f"{code}  {e}")
            continue
        if not ctype.startswith("image/") or len(blob) < 2000:
            print(f"{code}  unusable ({ctype})")
            continue
        (SPRITES / f"{code}.webp").write_bytes(shrink(blob))
        got += 1
    print(f"\nwrote {got} sprite(s)")


if __name__ == "__main__":
    main()
