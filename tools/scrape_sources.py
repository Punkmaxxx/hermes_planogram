# ruff: noqa
"""Resolve product image URLs from brand sitemaps into data/sprites/sources.csv.

Sitemap URLs end in the GTIN, so matching is exact, not fuzzy.
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
CATALOGUE = ROOT / "data" / "catalogue.csv"
OVERRIDES = ROOT / "data" / "sprites" / "sources.csv"
UA = "planogram-sprite-fetcher/1.0 (personal use)"

SITES = {
    "Woodstock": "https://www.woodstock-foods.com/sitemap.xml",
    "Field Day": "https://www.fielddayproducts.com/sitemap.xml",
}

GTIN_IN_URL = re.compile(r"-(\d{12})\.html")
IMAGE = re.compile(r"https://assets\.edgenet\.com/[0-9a-f-]{36}\?originalFileName=true")


def gtin_check(body11: str) -> str:
    total = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(body11))
    return body11 + str((10 - total % 10) % 10)


def sitemap_index(client: httpx.Client, url: str) -> dict[str, str]:
    """GTIN-12 -> product page URL."""
    out: dict[str, str] = {}
    try:
        r = client.get(url)
        if r.status_code != 200:
            print(f"  sitemap {r.status_code}: {url}", file=sys.stderr)
            return out
    except httpx.HTTPError as exc:
        print(f"  sitemap failed: {exc}", file=sys.stderr)
        return out
    for page in re.findall(r"https://[^\s<>\"]+\.html", r.text):
        m = GTIN_IN_URL.search(page)
        if m:
            out[m.group(1)] = page
    return out


def first_image(client: httpx.Client, page: str) -> str | None:
    try:
        r = client.get(page)
        if r.status_code != 200:
            return None
    except httpx.HTTPError:
        return None
    m = IMAGE.search(r.text)
    return m.group(0) if m else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--brand", action="append", choices=sorted(SITES))
    args = ap.parse_args()
    brands = args.brand or sorted(SITES)

    with CATALOGUE.open(newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if r["brand"] in brands]

    existing: dict[str, str] = {}
    if OVERRIDES.exists():
        with OVERRIDES.open(newline="") as fh:
            existing = {r["code"]: r["url"] for r in csv.DictReader(fh) if r.get("url")}

    found: dict[str, str] = {}
    with httpx.Client(timeout=20, follow_redirects=True,
                      headers={"User-Agent": UA}) as client:
        for brand in brands:
            print(f"{brand}: reading sitemap", file=sys.stderr)
            pages = sitemap_index(client, SITES[brand])
            print(f"{brand}: {len(pages)} product pages indexed", file=sys.stderr)
            todo = [r for r in rows if r["brand"] == brand and r["code"] not in existing]
            for i, row in enumerate(todo, 1):
                page = pages.get(gtin_check(row["upc"]))
                if not page:
                    continue
                url = first_image(client, page)
                if url:
                    found[row["code"]] = url
                if i % 20 == 0:
                    print(f"  {i}/{len(todo)}", file=sys.stderr)

    OVERRIDES.parent.mkdir(parents=True, exist_ok=True)
    merged = {**existing, **found}
    with OVERRIDES.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["code", "url"])
        for code in sorted(merged):
            w.writerow([code, merged[code]])

    print(f"resolved {len(found)} new · {len(merged)} total in {OVERRIDES.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
