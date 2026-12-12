# ruff: noqa
#!/usr/bin/env python3
"""Fetch sprites for rows whose source_url is already an image URL.

No page parsing: the URL is the asset. Rows are selected by image
extension, downscaled to 400 px WebP, and only written when missing.
"""
from __future__ import annotations

import argparse
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))

from fetch_brand_sprites import download, shrink  # noqa: E402
from site_gtin import open_db, resolve  # noqa: E402

SPRITES = ROOT / "web" / "sprites"
IMAGE = re.compile(r"\.(?:jpe?g|png|webp)(?:\?|$)", re.I)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--db")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    con = open_db(args.db)
    table, cols, upc_c, code_c, name_c, brand_c = resolve(con)
    rows = [
        (c, n, u)
        for c, n, u in con.execute(
            f"select p.{code_c}, p.{name_c}, p.source_url from {table} p "
            f"where coalesce(p.source_url, '') <> ''"
        )
        if u and IMAGE.search(u) and not any(SPRITES.glob(f"{c}.*"))
    ]
    if args.limit:
        rows = rows[: args.limit]
    print(f"{len(rows)} row(s) with a direct image URL and no sprite")
    got = miss = 0
    for code, name, url in rows:
        try:
            blob, ctype = download(url)
        except (urllib.error.HTTPError, ValueError) as e:
            print(f"{code}  {name}\n   {e}")
            miss += 1
            continue
        if not ctype.startswith("image/") or len(blob) < 2000:
            print(f"{code}  {name}\n   unusable ({ctype}, {len(blob)} bytes)")
            miss += 1
            continue
        small = shrink(blob)
        print(f"{code}  {name}\n   {len(blob)} -> {len(small)} bytes")
        if args.apply:
            (SPRITES / f"{code}.webp").write_bytes(small)
        got += 1
    print(f"\n{got} fetched, {miss} not" + ("" if args.apply else " - rerun with --apply"))


if __name__ == "__main__":
    main()
