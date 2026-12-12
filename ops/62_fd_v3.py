# ruff: noqa
#!/usr/bin/env python3
"""FD v3: sitemap cached locally; title-guarded matching (upc-exact must
agree with the description, else name-match); edgenet hero-image extraction;
FD18 pinned (tomato sauce, not soup); FD128 deferred (size decision pending).
Sprites + manifest written; --go appends upc dispositions."""
from __future__ import annotations

import csv
import io
import re
import sqlite3
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from planogram.upc import parse  # noqa: E402

GO = "--go" in sys.argv
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126 Safari/537.36")
BASE = "https://www.fielddayproducts.com"
CACHE = ROOT / ".audit/fd_sitemap.txt"
TOK = re.compile(r"[a-z0-9]+")
EDGENET = re.compile(r"https://assets\.edgenet\.com/[0-9a-f-]{36}", re.I)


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


if CACHE.exists():
    sitemap = CACHE.read_text(errors="replace")
    print("sitemap: from cache")
else:
    sitemap = fetch(f"{BASE}/sitemap.xml").decode("utf-8", "replace")
    CACHE.write_text(sitemap)
    print("sitemap: fetched and cached")
urls = re.findall(r"/our-products/product\.[^<\s]+\.html", sitemap)
print(f"sitemap product URLs: {len(urls)}")

PIN = {"FD18": "042563604035"}      # 'tomato sauce' - soup variants excluded
SKIP = {"FD128"}                    # maple syrup: size decision pending

by_upc: dict[str, str] = {}
by_name: list[tuple[set, str, str]] = []
for u in urls:
    m = re.search(r"([a-z0-9-]+)-(\d{8,14})\.html$", u)
    if not m:
        continue
    p = parse(m.group(2))
    if not p:
        continue
    by_upc.setdefault(p.value, u)
    by_name.append((set(TOK.findall(m.group(1))), p.value, u))


def slug_tokens(u: str) -> set[str]:
    m = re.search(r"product\.([a-z0-9-]+)-\d{8,14}\.html$", u)
    return set(TOK.findall(m.group(1))) if m else set()


con = sqlite3.connect(ROOT / "planogram.db")
con.row_factory = sqlite3.Row
rows = [dict(r) for r in con.execute(
    "SELECT code, upc, description FROM product WHERE brand = 'Field Day'"
    " ORDER BY code")]
have = {p.stem for p in (ROOT / "web/sprites").glob("*.webp")}
targets = [r for r in rows if r["code"] not in have and r["code"] not in SKIP]
print(f"targets: {len(targets)}\n")

proposals, miss = [], []
written = 0
for r in targets:
    code = r["code"]
    desc = (r["description"] or "").strip()
    dtoks = set(TOK.findall(desc.lower()))
    pin_upc = PIN.get(code)
    upc = (r["upc"] or "").strip()
    p = parse(upc) if upc.isdigit() else None
    url = by_upc.get(p.value) if p else None
    how = ""
    if pin_upc:
        url = by_upc.get(pin_upc)
        how = "pinned"
    elif url is not None:
        contain = len(dtoks & slug_tokens(url)) / max(1, len(dtoks))
        if contain < 0.5:
            print(f"  {code}: catalogue UPC {upc} points at a DIFFERENT product"
                  f" ({url.rsplit('/',1)[-1][:44]}) — name-matching instead",
                  flush=True)
            url = None
    if url is None and not pin_upc:
        scored = []
        for stoks, val, u in by_name:
            if re.search(r"-100\d+\.html$", u) and pin_upc is None:
                continue
            s = (len(dtoks & stoks) / max(1, len(dtoks)),
                 len(stoks & dtoks) / max(1, len(stoks)))
            scored.append((s, val, u))
        scored.sort(reverse=True)
        if scored:
            best = scored[0][0][0]
            top = [x for x in scored
                   if x[0][0] >= best - 0.02 and x[0][0] >= 0.6]
            if len(top) == 1:
                url, how = top[0][2], "name-match"
                if url != by_upc.get(p.value, url) and p:
                    proposals.append((code, p.value and url))
            elif top:
                alts = ", ".join(f"{v} ({u.rsplit('/',1)[-1][:36]})"
                                 for _s, v, u in top[:3])
                miss.append(f"{code} AMBIGUOUS: {alts}")
                continue
            else:
                miss.append(f"{code} no name-match >= 0.6")
                continue
        else:
            miss.append(f"{code} empty index")
            continue
    if url is None:
        miss.append(f"{code} unresolved")
        continue
    true_upc = re.search(r"-(\d{8,14})\.html$", url).group(1)
    proposals.append((code, true_upc, url))
    try:
        html = fetch(url).decode("utf-8", "replace")
        m = EDGENET.search(html)
        if not m:
            miss.append(f"{code} page without edgenet image")
            continue
        blob = fetch(m.group(0))
        (ROOT / "web/sprites" / f"{code}.webp").write_bytes(shrink(blob))
        written += 1
        print(f"  {code}  [{how or 'upc-exact'}]  sprite written", flush=True)
    except Exception as exc:  # noqa: BLE001
        miss.append(f"{code} FETCH FAIL: {exc}")
    time.sleep(1.2)

print(f"\nsprites written: {written}; deferred: {len(miss)}")
for m in miss:
    print(f"  {m}")

print("\n== proposed catalogue UPC corrections ==")
for code, true_upc, url in proposals:
    r = next(x for x in targets if x["code"] == code)
    cur = (r["upc"] or "").strip()
    p = parse(true_upc)
    flag = "" if cur and p and p.value == cur else "   <-- CORRECTION"
    print(f"  {code}: {cur!r} -> {p.value if p else true_upc}{flag}")

if GO:
    dispo = ROOT / "data/disposition.csv"
    with dispo.open(newline="") as fh:
        existing = list(csv.DictReader(fh))
    have2 = {(r["code"], r["action"]) for r in existing}
    added = []
    for code, true_upc, url in proposals:
        if (code, "upc") in have2:
            continue
        p = parse(true_upc)
        if not p:
            continue
        added.append({"code": code, "action": "upc", "new_brand": "",
                      "new_category": "", "new_upc": p.value,
                      "reason": "true UPC from fielddayproducts.com slug",
                      "source": url})
    if added:
        with dispo.open("a", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(existing[0].keys()),
                               lineterminator="\n")
            w.writerows(added)
        print(f"  appended {len(added)} dispositions")

mf = ROOT / "data/sprites/sources.csv"
with mf.open(newline="") as fh:
    mrows = list(csv.DictReader(fh))
mhave = {r["code"] for r in mrows}
newm = [{"code": code, "url": url} for code, _u, url in proposals
        if code not in mhave and (ROOT / "web/sprites" / f"{code}.webp").exists()]
if newm:
    with mf.open("a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(mrows[0].keys()),
                           lineterminator="\n")
        w.writerows(newm)
    print(f"  manifest: appended {len(newm)} rows")
print("62_fd_v3: OK")
