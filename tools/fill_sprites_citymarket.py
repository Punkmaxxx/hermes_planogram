# ruff: noqa
"""Fill missing sprites from CityMarket listings, matched on description."""

from __future__ import annotations

import argparse
import io
import json
import re
import sqlite3
import time
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "planogram.db"
DIR = next((p for p in (ROOT / "web" / "sprites", ROOT / "data" / "sprites") if p.is_dir()),
           ROOT / "web" / "sprites")
CACHE = ROOT / "data" / "citymarket"
MANIFEST = DIR / "_manifest.json"
UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/124.0 Safari/537.36"
PACK = re.compile(r"\b\d+\s*/\s*\d+(?:\.\d+)?\s*(?:oz|fz|lb|ct|g)\b", re.I)
SKU = re.compile(r"\[unfi[^\]]*\]", re.I)
MAX_H = 480


def get(url: str, timeout: int = 30) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def norm(text: str) -> str:
    t = SKU.sub(" ", text.lower())
    t = PACK.sub(" ", t)
    t = re.sub(r"[^a-z0-9 ]+", " ", t)
    return " ".join(w for w in t.split() if len(w) > 2)


def listings() -> dict[str, str]:
    """normalised title -> image URL, from cached sitemaps."""
    CACHE.mkdir(parents=True, exist_ok=True)
    out: dict[str, str] = {}
    index = CACHE / "index.xml"
    if not index.is_file():
        index.write_bytes(get("https://citymarket.provisions.coop/sitemap.xml"))
    maps = [u for u in re.findall(r"<loc>\s*(.*?)\s*</loc>", index.read_text(), re.S)
            if "products" in u]
    for i, sm in enumerate(maps, 1):
        f = CACHE / f"sitemap-{i}.xml"
        if not f.is_file():
            try:
                f.write_bytes(get(sm))
            except Exception as e:
                print(f"  {sm.split('/')[-1]}: {e}")
                continue
            time.sleep(1.2)
        raw = f.read_text(errors="replace")
        for block in re.findall(r"<url>(.*?)</url>", raw, re.S):
            t = re.search(r"<image:title>(.*?)</image:title>", block, re.S)
            im = re.search(r"<image:loc>(.*?)</image:loc>", block, re.S)
            if not t or not im:
                continue
            src = im.group(1).replace("&amp;", "&")
            if "Image_Coming_Soon" in src:
                continue
            key = norm(t.group(1).replace("&amp;", "&"))
            if key:
                out.setdefault(key, src)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--brand")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    print("indexing listings")
    pool = listings()
    print(f"{len(pool)} usable listings")

    con = sqlite3.connect(DB)
    sql = "select code, brand, description from product where description <> ''"
    if a.brand:
        sql += " and brand = ?"
    rows = con.execute(sql, ((a.brand,) if a.brand else ())).fetchall()
    con.close()

    todo = [(c, b, d) for c, b, d in rows if not (DIR / f"{c}.webp").is_file()]
    if a.limit:
        todo = todo[:a.limit]
    print(f"{len(todo)} missing sprites")

    prov = json.loads((DIR / "_citymarket.json").read_text()) \
        if (DIR / "_citymarket.json").is_file() else {}
    n = 0

    for code, brand, desc in todo:
        key = norm(desc)
        if not key:
            continue
        src = pool.get(key)
        if not src:
            best, score = None, 0.0
            words = set(key.split())
            for k, v in pool.items():
                overlap = len(words & set(k.split())) / max(1, len(words))
                if overlap > score:
                    best, score = v, overlap
            if score >= 0.85:
                src = best
        if not src:
            continue
        print(f"  {code}  {desc[:60]}")
        if a.dry_run:
            continue
        try:
            im = Image.open(io.BytesIO(get(src))).convert("RGBA")
            im.load()
            im.thumbnail((MAX_H * 2, MAX_H))
            im.save(DIR / f"{code}.webp", "WEBP", quality=88, method=6)
        except Exception as e:
            print(f"    {e}")
            continue
        prov[code] = src
        n += 1
        time.sleep(0.3)

    if not a.dry_run:
        (DIR / "_citymarket.json").write_text(json.dumps(prov, indent=1, sort_keys=True))
        files = {p.stem for p in DIR.glob("*.webp")}
        MANIFEST.write_text(json.dumps(sorted(files)))
        print(f"\nwrote {n}; manifest now {len(files)}")


main()