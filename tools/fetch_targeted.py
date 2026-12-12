# ruff: noqa
"""Fetch a per-product sprite from image search.

DuckDuckGo image JSON with retry/backoff. Takes the first candidate that decodes
and passes size/shape checks, saves WebP, registers it.
Provenance goes to _targeted.json so bad picks can be traced and redone.
"""

from __future__ import annotations

import argparse
import io
import json
import re
import sqlite3
import time
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "planogram.db"
DIR = next((p for p in (ROOT / "web" / "sprites", ROOT / "data" / "sprites") if p.is_dir()),
           ROOT / "web" / "sprites")
MANIFEST, PROV = DIR / "_manifest.json", DIR / "_targeted.json"
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/124.0 Safari/537.36")
MAX_H = 420

GOOD = ("walmartimages", "instacart", "freshop", "cloudfront", "target", "kroger",
        "amazon", "shop", "cdn", "images.", "media.", "product", "s3.")
BAD = ("wixmp", "pinimg", "deviantart", "wiki.gallery", "fandom", "lookaside",
       "ytimg", "blogspot")


def get(url: str, referer: str = "https://duckduckgo.com/", timeout: int = 20) -> bytes:
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept": "text/html,application/json,image/*,*/*",
        "Accept-Language": "en-US,en;q=0.9",
        "Referer": referer,
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def search_ddg(query: str) -> list[str]:
    html = get("https://duckduckgo.com/?q=" + urllib.parse.quote(query)
               + "&iax=images&ia=images").decode("utf-8", "replace")
    m = re.search(r'vqd=["\']?([\d-]+)', html)
    if not m:
        return []
    payload = get("https://duckduckgo.com/i.js?l=us-en&o=json&q="
                  + urllib.parse.quote(query) + "&vqd=" + m.group(1) + "&f=,,,&p=1")
    try:
        data = json.loads(payload)
    except json.JSONDecodeError:
        return []
    return [r.get("image") for r in data.get("results", []) if r.get("image")]


def rank(urls: list[str]) -> list[str]:
    def score(u: str) -> int:
        host = urllib.parse.urlparse(u).netloc.lower()
        s = 0
        if any(g in host for g in GOOD):
            s -= 4
        if any(b in host for b in BAD):
            s += 4
        return s
    return sorted(dict.fromkeys(urls), key=score)


def search(query: str, retries: int = 3) -> list[str]:
    for attempt in range(retries + 1):
        try:
            found = search_ddg(query)
            if found:
                print(f"  {len(found)} candidates")
                return rank(found)
        except Exception as e:
            print(f"  search: {e}")
        if attempt < retries:
            time.sleep(8 * (attempt + 1))
    return []


def usable(raw: bytes) -> Image.Image | None:
    try:
        im = Image.open(io.BytesIO(raw))
        im.load()
    except Exception:
        return None
    w, h = im.size
    if h < 200 or w < 80:
        return None
    if not 0.3 <= w / h <= 2.8:
        return None
    return im.convert("RGBA")


def sync() -> int:
    files = {p.stem for p in DIR.glob("*.webp")}
    MANIFEST.write_text(json.dumps(sorted(files)))
    return len(files)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=10)
    ap.add_argument("--only", nargs="*", help="specific product codes; bypasses --limit")
    ap.add_argument("--sleep", type=float, default=2.0)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    print(f"sprites dir: {DIR}")
    con = sqlite3.connect(DB)
    rows = con.execute("select code, brand, description from product order by code").fetchall()
    con.close()

    todo = [(c, b, d) for c, b, d in rows
            if (a.force or not (DIR / f"{c}.webp").is_file())
            and (not a.only or c in a.only)]
    if not a.only:
        todo = todo[:a.limit]

    print(f"{len(todo)} to attempt")
    prov = json.loads(PROV.read_text()) if PROV.is_file() else {}
    done = 0

    for code, brand, desc in todo:
        query = f"{brand} {desc}"
        print(f"\n{code}  {query}")
        urls = search(query)
        if a.dry_run:
            for u in urls[:3]:
                print(f"    {u[:110]}")
            time.sleep(a.sleep)
            continue
        for u in urls:
            try:
                im = usable(get(u, referer="https://duckduckgo.com/", timeout=15))
            except Exception:
                continue
            if im is None:
                continue
            im.thumbnail((MAX_H * 2, MAX_H))
            im.save(DIR / f"{code}.webp", "WEBP", quality=86, method=6)
            prov[code] = u
            done += 1
            print(f"  ok {im.size[0]}x{im.size[1]}  {u[:90]}")
            break
        else:
            print("  no usable image")
        time.sleep(a.sleep)

    PROV.write_text(json.dumps(prov, indent=1, sort_keys=True))
    if not a.dry_run:
        print(f"\nwrote {done}; manifest now {sync()}")


main()
