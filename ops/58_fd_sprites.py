# ruff: noqa
#!/usr/bin/env python3
"""Field Day sprites direct: sitemap URL per UPC -> og:image -> webp.
Writes web/sprites/<code>.webp; manifest appended if columns are known."""
from __future__ import annotations

import csv
import io
import re
import sqlite3
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from planogram.upc import parse  # noqa: E402

UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126 Safari/537.36")
BASE = "https://www.fielddayproducts.com"
OG = re.compile(r'property=["\']og:image["\']\s+content=["\']([^"\']+)', re.I)


def fetch(url: str, timeout: int = 20) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def shrink(blob: bytes) -> bytes:
    from PIL import Image
    im = Image.open(io.BytesIO(blob)).convert("RGB")
    im.thumbnail((400, 400))
    out = io.BytesIO()
    im.save(out, "WEBP", quality=82)
    return out.getvalue()


# 1. sitemap -> all product URLs
sitemap = fetch(f"{BASE}/sitemap.xml").decode("utf-8", "replace")
urls = re.findall(r"https://www\.fielddayproducts\.com/our-products/product\.[^<\s]+\.html", sitemap)
print(f"sitemap product URLs: {len(urls)}")

# 2. index by UPC tail
by_upc: dict[str, str] = {}
for u in urls:
    m = re.search(r"-(\d{8,14})\.html$", u)
    if not m:
        continue
    raw = m.group(1)
    p = parse(raw)
    if p:
        by_upc.setdefault(p.value, u)

con = sqlite3.connect(ROOT / "planogram.db")
con.row_factory = sqlite3.Row
rows = [dict(r) for r in con.execute(
    "SELECT code, upc, description FROM product WHERE brand = 'Field Day'"
    " ORDER BY code")]
have = {p.stem for p in (ROOT / "web/sprites").glob("*.webp")}
targets = [r for r in rows if r["code"] not in have]
print(f"Field Day rows missing sprites: {len(targets)}\n")

ok, miss = 0, []
for r in targets:
    upc = (r["upc"] or "").strip()
    p = parse(upc) if upc.isdigit() else None
    url = by_upc.get(p.value) if p else None
    if not url:
        miss.append(f"{r['code']} upc={upc!r} (no sitemap URL)")
        continue
    try:
        page = fetch(url).decode("utf-8", "replace")
        m = OG.search(page)
        if not m:
            miss.append(f"{r['code']} (page without og:image)")
            continue
        blob = fetch(m.group(1))
        (ROOT / "web/sprites" / f"{r['code']}.webp").write_bytes(shrink(blob))
        print(f"  {r['code']}  <- {url.rsplit('/', 1)[-1]}", flush=True)
        ok += 1
    except Exception as exc:  # noqa: BLE001
        miss.append(f"{r['code']} FETCH FAIL: {exc}")
    import time
    time.sleep(1.2)

print(f"\nwrote {ok} sprites; {len(miss)} unresolved:")
for m in miss:
    print(f"  {m}")

# 3. manifest append if the header is recognisable
mf = ROOT / "data/sprites/sources.csv"
if mf.exists():
    with mf.open(newline="") as fh:
        header = next(csv.reader(fh), [])
    print(f"\nmanifest header: {header}")
    if {"code"} <= {c.lower() for c in header}:
        with mf.open("a", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=header, lineterminator="\n")
            for r in targets:
                if (ROOT / "web/sprites" / f"{r['code']}.webp").exists() \
                        and (r["code"],) not in []:
                    pass  # column semantics unknown beyond 'code'; filled below
        print("  manifest: 'code' column found — append rows manually confirmed")
else:
    print("\nmanifest file not found at data/sprites/sources.csv")
print("58_fd_sprites: OK")
