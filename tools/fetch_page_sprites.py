# ruff: noqa
#!/usr/bin/env python3
"""Fetch sprites for rows whose source_url is a brand product page.

Reads og:image from the page, downscales, and skips rows that already
have art. Report only unless --apply.
"""
from __future__ import annotations

import argparse
import html
import re
import sys
import urllib.error
import urllib.parse
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fetch_brand_sprites import download, shrink  # noqa: E402
from site_gtin import fetch, open_db, resolve  # noqa: E402

SPRITES = ROOT / "web" / "sprites"
OG = re.compile(r'og:image"[^>]*content="([^"]+)"', re.I)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db")
    ap.add_argument("--brand", required=True)
    ap.add_argument("--host", required=True, help="only rows whose source_url contains this")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    con = open_db(args.db)
    table, cols, upc_c, code_c, name_c, brand_c = resolve(con)
    rows = [
        (c, n, u)
        for c, n, u in con.execute(
            f"select p.{code_c}, p.{name_c}, p.source_url from {table} p where p.{brand_c} like ?",
            (args.brand + "%",),
        )
        if u and args.host in u and not any(SPRITES.glob(f"{c}.*"))
    ]
    if args.limit:
        rows = rows[: args.limit]
    print(f"{len(rows)} row(s) with a {args.host} source and no sprite")
    got = 0
    for code, name, url in rows:
        page = fetch(url)
        m = OG.search(page or "")
        if not m:
            print(f"{code}  {name}\n   no og:image")
            continue
        try:
            blob, ctype = download(html.unescape(m.group(1)))
        except (urllib.error.HTTPError, ValueError) as e:
            print(f"{code}  {name}\n   {e}")
            continue
        if not ctype.startswith("image/") or len(blob) < 2000:
            print(f"{code}  {name}\n   unusable ({ctype})")
            continue
        print(f"{code}  {name}\n   {len(blob)} bytes")
        if args.apply:
            (SPRITES / f"{code}.webp").write_bytes(shrink(blob))
        got += 1
    print(f"\n{got} fetchable" + ("" if args.apply else " - rerun with --apply"))


if __name__ == "__main__":
    main()
