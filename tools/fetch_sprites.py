# ruff: noqa
"""Fetch product photos, normalise to 128px webp icons under web/sprites/.

Sources, in order: data/sprites/sources.csv (code,url) then Open Food Facts.
Idempotent: existing sprites are skipped unless --force.

Writes web/sprites/_manifest.json at the end of every run so the client only
requests sprites that exist.
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parent.parent
CATALOGUE = ROOT / "data" / "catalogue.csv"
OVERRIDES = ROOT / "data" / "sprites" / "sources.csv"
OUT = ROOT / "web" / "sprites"
MISSING = ROOT / "data" / "sprites" / "missing.txt"
MANIFEST = OUT / "_manifest.json"

SIZE = 128
UA = "planogram-sprite-fetcher/1.0 (personal use)"
OFF = "https://world.openfoodfacts.org/cgi/search.pl"
MAX_BYTES = 8 * 1024 * 1024


def trim(im: Image.Image) -> Image.Image:
    """Crop uniform border so the product fills the frame."""
    im = im.convert("RGBA")
    if im.width < 8 or im.height < 8:
        return im
    bg = Image.new("RGBA", im.size, im.getpixel((0, 0)))
    diff = ImageChops.difference(im.convert("RGB"), bg.convert("RGB")).convert("L")
    box = diff.point(lambda v: 255 if v > 12 else 0).getbbox()
    return im.crop(box) if box else im


def to_icon(raw: bytes) -> bytes:
    im = Image.open(io.BytesIO(raw))
    im.load()
    im = trim(im)
    im.thumbnail((SIZE, SIZE), Image.LANCZOS)
    canvas = Image.new("RGBA", (SIZE, SIZE), (0, 0, 0, 0))
    canvas.paste(im, ((SIZE - im.width) // 2, (SIZE - im.height) // 2), im)
    buf = io.BytesIO()
    canvas.save(buf, "WEBP", quality=80, method=6)
    return buf.getvalue()


def load_overrides() -> dict[str, str]:
    if not OVERRIDES.exists():
        return {}
    with OVERRIDES.open(newline="") as fh:
        return {r["code"].strip(): r["url"].strip() for r in csv.DictReader(fh) if r.get("url")}


def search_off(client: httpx.Client, brand: str, description: str) -> str | None:
    try:
        r = client.get(OFF, params={
            "search_terms": f"{brand} {description}", "search_simple": 1,
            "action": "process", "json": 1, "page_size": 5,
            "fields": "image_front_url,product_name,brands",
        })
        if r.status_code != 200:
            return None
        for p in r.json().get("products", []):
            url = p.get("image_front_url")
            if url and url.startswith("http"):
                return url
    except (httpx.HTTPError, ValueError):
        return None
    return None


def fetch(client: httpx.Client, url: str) -> bytes | None:
    try:
        with client.stream("GET", url) as r:
            if r.status_code != 200:
                return None
            if not r.headers.get("content-type", "").startswith("image/"):
                return None
            buf = bytearray()
            for chunk in r.iter_bytes():
                buf += chunk
                if len(buf) > MAX_BYTES:
                    return None
            return bytes(buf)
    except httpx.HTTPError:
        return None


def one(client: httpx.Client, row: dict, overrides: dict[str, str], force: bool) -> tuple[str, str]:
    code = row["code"]
    dest = OUT / f"{code}.webp"
    if dest.exists() and not force:
        return code, "kept"

    url = overrides.get(code)
    if not url:
        url = search_off(client, row["brand"], row["description"])
        time.sleep(0.4)
    if not url:
        return code, "no source"

    raw = fetch(client, url)
    if not raw:
        return code, f"download failed {url}"
    try:
        dest.write_bytes(to_icon(raw))
    except (OSError, ValueError) as exc:
        return code, f"bad image {exc}"
    return code, "ok"


def write_manifest() -> None:
    codes = sorted(p.stem for p in OUT.glob("*.webp"))
    MANIFEST.write_text(json.dumps(codes))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--brand", help="only this brand")
    ap.add_argument("--limit", type=int, help="stop after N products")
    ap.add_argument("--force", action="store_true", help="overwrite existing sprites")
    ap.add_argument("--dry-run", action="store_true", help="resolve sources, write nothing")
    args = ap.parse_args()

    OUT.mkdir(parents=True, exist_ok=True)
    MISSING.parent.mkdir(parents=True, exist_ok=True)

    with CATALOGUE.open(newline="") as fh:
        rows = [r for r in csv.DictReader(fh) if not args.brand or r["brand"] == args.brand]
    if args.limit:
        rows = rows[: args.limit]

    overrides = load_overrides()
    results: list[tuple[str, str]] = []
    with httpx.Client(timeout=15, follow_redirects=True,
                      headers={"User-Agent": UA}) as client, \
         ThreadPoolExecutor(max_workers=4) as pool:
        for i, (code, status) in enumerate(
                pool.map(lambda r: one(client, r, overrides, args.force or args.dry_run), rows), 1):
            results.append((code, status))
            if i % 25 == 0:
                print(f"  {i}/{len(rows)}", file=sys.stderr)

    ok = [c for c, s in results if s == "ok"]
    kept = [c for c, s in results if s == "kept"]
    bad = [(c, s) for c, s in results if s not in ("ok", "kept")]

    MISSING.write_text("\n".join(f"{c}\t{s}" for c, s in bad) + ("\n" if bad else ""))
    write_manifest()
    print(f"wrote {len(ok)} · kept {len(kept)} · unresolved {len(bad)}")
    print(f"unresolved listed in {MISSING.relative_to(ROOT)}")
    print(f"manifest: {len(list(OUT.glob('*.webp')))} sprites")
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())
