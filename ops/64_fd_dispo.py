# ruff: noqa
#!/usr/bin/env python3
"""Field Day UPC corrections: re-derive for ALL FD rows (sprite state
irrelevant), pins for FD18/FD65, FD128 deferred. Appends dispositions idempotently."""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from planogram.upc import parse  # noqa: E402

CACHE = ROOT / ".audit/fd_sitemap.txt"
TOK = re.compile(r"[a-z0-9]+")
PIN = {"FD18": "042563604035",           # tomato sauce (not soup)
       "FD65": "042563606036"}           # almond-butter pretzels, case-derived
SKIP = {"FD128"}                          # maple syrup: size decision pending

sitemap = CACHE.read_text(errors="replace")
urls = re.findall(r"/our-products/product\.[^<\s]+\.html", sitemap)

con = sqlite3 if False else None  # noqa: F811 (placeholder to keep flake quiet)
import sqlite3  # noqa: E402
con = sqlite3.connect(ROOT / "planogram.db")
con.row_factory = sqlite3.Row
rows = [dict(r) for r in con.execute(
    "SELECT code, upc, description FROM product WHERE brand = 'Field Day'"
    " ORDER BY code")]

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


dispo = ROOT / "data/disposition.csv"
with dispo.open(newline="") as fh:
    existing = list(csv.DictReader(fh))
have = {(r["code"], r["action"]) for r in existing}
added = []
for r in rows:
    code = r["code"]
    if code in SKIP or (code, "upc") in have:
        continue
    desc = (r["description"] or "").strip()
    dtoks = set(TOK.findall(desc.lower()))
    pin_upc = PIN.get(code)
    upc = (r["upc"] or "").strip()
    p = parse(upc) if upc.isdigit() else None
    url = by_upc.get(pin_upc) if pin_upc else (
        by_upc.get(p.value) if p else None)
    how = "pinned" if pin_upc else ""
    if url is not None and not pin_upc:
        contain = len(dtoks & (slug_tokens(url) or set())) / max(1, len(dtoks))
        if contain < 0.5:
            url = None
    if url is None:
        scored = []
        for stoks, val, u in by_name:
            case = bool(re.search(r"-100\d+\.html$", u))
            inter = len(dtoks & stoks)
            c = inter / max(1, len(dtoks))
            pr = inter / max(1, len(stoks))
            score = (0 if c == 0 else 2 * c * pr / (c + pr), c, pr)
            scored.append((score, val, u, case))
        unit = [s for s in scored if not s[3] and s[0][0] >= 0.55]
        case = [s for s in scored if s[3] and s[0][0] >= 0.55]
        pool = unit or case
        if not pool:
            continue
        pool.sort(reverse=True)
        best = pool[0][0][0]
        top = [x for x in pool if x[0][0] >= best - 0.02]
        if len(top) != 1:
            print(f"  AMBIGUOUS {code}: "
                  + ", ".join(f"{x[1]}" for x in top[:3]))
            continue
        url = top[0][2]
        how = "name-match" + (" (case-derived)" if top[0][3] else "")
    m = re.search(r"-(\d{8,14})\.html$", url)
    if not m:
        continue
    true_p = parse(m.group(1))
    if not true_p:
        continue
    cur = (r["upc"] or "").strip()
    if cur and true_p.value == cur:
        continue
    added.append({"code": code, "action": "upc", "new_brand": "",
                  "new_category": "", "new_upc": true_p.value,
                  "reason": f"true UPC from fielddayproducts.com slug [{how}]",
                  "source": url})
    print(f"  {code}: {cur!r} -> {true_p.value}  [{how}]")

if added:
    with dispo.open("a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(existing[0].keys()),
                           lineterminator="\n")
        w.writerows(added)
print(f"  appended {len(added)} dispositions")
print("64_fd_dispo: OK")
