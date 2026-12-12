# ruff: noqa
#!/usr/bin/env python3
"""Track B: UNFI-Carlisle lookup via provisions.coop search pages.
Extracts product links by UNFI number, scans pages for UPCs. Read-only."""
from __future__ import annotations

import re
from pathlib import Path
import sqlite3
import sys
import time
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from planogram.upc import parse  # noqa: E402

UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126 Safari/537.36")
UNFI = re.compile(r"UNFI-CARLISLE\s*#(\d+)", re.I)
LINK = re.compile(r'href="(/products/[^"]+)"')
UPCPAT = re.compile(r'(?:upc|gtin)[\'"\s:]{1,4}0?(\d{11,14})', re.I)


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=25) as r:
        return r.read().decode("utf-8", "replace")


con = sqlite3.connect(ROOT / "planogram.db")
con.row_factory = sqlite3.Row
rows = [dict(r) for r in con.execute(
    "SELECT code, brand, description FROM product"
    " WHERE (upc IS NULL OR upc = '') ORDER BY code")]
numbered = []
seen_num = {}
for r in rows:
    m = UNFI.search(r["description"] or "")
    if m:
        numbered.append(r)
        seen_num.setdefault(m.group(1), r["code"])
print(f"{len(numbered)} rows carry UNFI-Carlisle numbers\n", flush=True)

for num, code in sorted(seen_num.items()):
    q = urllib.parse.quote(num)
    url = f"https://citymarket.provisions.coop/search?Query={q}"
    print(f"[{code}] UNFI #{num}", flush=True)
    try:
        page = fetch(url)
    except Exception as exc:  # noqa: BLE001
        print(f"    SEARCH FAIL: {exc}", flush=True)
        time.sleep(2)
        continue
    links = list(dict.fromkeys(LINK.findall(page)))[:2]
    if not links:
        print("    (no product links in search results)", flush=True)
        continue
    for link in links:
        try:
            prod = fetch("https://citymarket.provisions.coop" + link)
        except Exception as exc:  # noqa: BLE001
            print(f"    PRODUCT FAIL {link}: {exc}", flush=True)
            continue
        cands = []
        for m in UPCPAT.finditer(prod):
            p = parse(m.group(1))
            if p and p.value not in [c[0] for c in cands]:
                cands.append((p.value, link))
        if cands:
            for gtin, link2 in cands[:3]:
                print(f"    {gtin}  ({link2})", flush=True)
        else:
            print(f"    (no UPC pattern on {link})", flush=True)
        time.sleep(2)
    time.sleep(2)

print("\n(read-only; nothing was written)")
