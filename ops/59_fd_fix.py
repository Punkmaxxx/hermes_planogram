# ruff: noqa
#!/usr/bin/env python3
"""Field Day close-out: name-match true UPCs from the site sitemap, fetch
sprites (og:image with <img> fallback), propose catalogue UPC corrections.
Sprites written in both modes; --go also appends upc dispositions."""
from __future__ import annotations

import csv
import io
import re
import sqlite3
import sys
import time
import urllib.request
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from planogram.upc import parse  # noqa: E402

GO = "--go" in sys.argv
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126 Safari/537.36")
BASE = "https://www.fielddayproducts.com"
OG = re.compile(r'property=["\']og:image["\']\s+content=["\']([^"\']+)', re.I)
IMG = re.compile(r'<img[^>]+src=["\']([^"\']+\.(?:jpg|jpeg|png|webp)[^"\']*)', re.I)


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


def page_image(html: str) -> str:
    m = OG.search(html)
    if m:
        return m.group(1)
    for src in IMG.findall(html):
        low = src.lower()
        if any(k in low for k in ("logo", "icon", "banner", "sprite")):
            continue
        if "/images/" in low or "/products/" in low or "product" in low:
            return src
    return ""


sitemap = fetch(f"{BASE}/sitemap.xml").decode("utf-8", "replace")
urls = re.findall(r"https://www\.fielddayproducts\.com/our-products/product\.[^<\s]+\.html", sitemap)
print(f"sitemap URLs: {len(urls)}")

TOK = re.compile(r"[a-z0-9]+")
by_upc: dict[str, str] = {}
by_name: list[tuple[set, str, str]] = []  # (tokens, upc, url)
for u in urls:
    m = re.search(r"([a-z0-9-]+)-(\d{8,14})\.html$", u)
    if not m:
        continue
    name_part, raw = m.group(1), m.group(2)
    p = parse(raw)
    if not p:
        continue
    by_upc.setdefault(p.value, u)
    by_name.append((set(TOK.findall(name_part)), p.value, u))

con = sqlite3.connect(ROOT / "planogram.db")
con.row_factory = sqlite3.Row
rows = [dict(r) for r in con.execute(
    "SELECT code, upc, description FROM product WHERE brand = 'Field Day' ORDER BY code")]
have = {p.stem for p in (ROOT / "web/sprites").glob("*.webp")}
targets = [r for r in rows if r["code"] not in have]
print(f"targets: {len(targets)}\n")

proposals: list[tuple[str, str, str]] = []  # code, new_upc, url
miss: list[str] = []
for r in targets:
    desc = (r["description"] or "").strip()
    dtoks = set(TOK.findall(desc.lower()))
    upc = (r["upc"] or "").strip()
    p = parse(upc) if upc.isdigit() else None
    url = by_upc.get(p.value) if p else None
    how = "upc-exact"
    if url is None:
        scored = []
        for stoks, val, u in by_name:
            if re.search(r"-100\d+\.html$", u):   # case codes: URL-level exclusion
                continue
            inter = len(dtoks & stoks)
            score = (inter / max(1, len(dtoks)),
                     SequenceMatcher(None, " ".join(sorted(dtoks)),
                                     " ".join(sorted(stoks))).ratio())
            scored.append((score, val, u))
        scored.sort(reverse=True)
        best = scored[0][0][0] if scored else 0.0
        top = [s for s in scored
               if s[0][0] >= best - 0.02 and s[0][0] >= 0.6]
        if len(top) == 1:
            url, how = top[0][2], "name-match"
        elif top:
            alts = ", ".join(f"{v} ({u.rsplit('/',1)[-1][:40]})" for _sc, v, u in top[:3])
            miss.append(f"{r['code']} AMBIGUOUS: {alts}")
            continue
        else:
            miss.append(f"{r['code']} no name-match >= 0.55")
            continue
    proposals.append((r["code"], [v for v in [by_upc.get("x")] and []] and "" or
                      (re.search(r"-(\d{8,14})\.html$", url).group(1)), url))
    try:
        html = fetch(url).decode("utf-8", "replace")
        img = page_image(html)
        if not img:
            miss.append(f"{r['code']} page without any image ({how})")
            continue
        if img.startswith("/"):
            img = BASE + img
        (ROOT / "web/sprites" / f"{r['code']}.webp").write_bytes(
            shrink(fetch(img)))
        print(f"  {r['code']}  [{how}]  <- {url.rsplit('/', 1)[-1]}", flush=True)
    except Exception as exc:  # noqa: BLE001
        miss.append(f"{r['code']} FETCH FAIL: {exc}")
    time.sleep(1.2)

print(f"\nsprites written this pass; {len(miss)} deferred:")
for m in miss:
    print(f"  {m}")

print("\n== proposed UPC corrections (manufacturer's own site) ==")
for code, new_upc, url in proposals:
    r = next(x for x in targets if x["code"] == code)
    print(f"  {code}: {r['upc']!r} -> {new_upc}  ({url.rsplit('/', 1)[-1]})")

if GO and proposals:
    dispo = ROOT / "data/disposition.csv"
    with dispo.open(newline="") as fh:
        existing = list(csv.DictReader(fh))
    have = {(r["code"], r["action"]) for r in existing}
    added = []
    for code, new_upc, url in proposals:
        if (code, "upc") in have:
            continue
        p = parse(new_upc)
        if not p:
            continue
        added.append({"code": code, "action": "upc", "new_brand": "",
                      "new_category": "", "new_upc": p.value,
                      "reason": "true UPC from fielddayproducts.com product slug",
                      "source": url})
    if added:
        with dispo.open("a", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(existing[0].keys()),
                               lineterminator="\n")
            w.writerows(added)
        print(f"  appended {len(added)} upc dispositions (apply via ops/28)")

print("59_fd_fix: OK")
