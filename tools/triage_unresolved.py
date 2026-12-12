# ruff: noqa
#!/usr/bin/env python3
"""Score unresolved rows against the site index and OFF. No writes."""
from __future__ import annotations

import importlib.util
import json
import sqlite3
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("w", ROOT / "tools" / "woodstock.py")
w = importlib.util.module_from_spec(spec)
sys.argv = ["w"]
spec.loader.exec_module(w)

UA = {"User-Agent": "planogram/0.5 (personal use)"}
STOP = {"organic", "woodstock"}


def jaccard(a: str, b: str) -> float:
    ta = {t for t in a.split() if t not in STOP}
    tb = {t for t in b.split() if t not in STOP}
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def off(name: str) -> list[dict]:
    q = urllib.parse.urlencode({
        "search_terms": name, "fields": "code,product_name,brands",
        "page_size": "20",
    })
    req = urllib.request.Request(
        f"https://world.openfoodfacts.org/api/v2/search?{q}", headers=UA)
    for i in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r).get("products", [])
        except Exception:  # noqa: BLE001
            time.sleep(2 + i * 3)
    return []


index = [(w.base(n), slug, w.key(g)) for slug, g, n in w.parse_index(w.load_index())]
con = sqlite3.connect(ROOT / "planogram.db")
rows = [
    (code, desc or "")
    for code, desc in con.execute(
        "SELECT code, description FROM product WHERE brand='Woodstock'")
    if code[1:].isdigit()
]
rows.sort(key=lambda r: int(r[0][1:]))

out = ["code,description,site_score,site_match,off_score,off_code,off_name,verdict"]
for code, desc in rows:
    b = w.base(desc)
    site = max(((jaccard(b, ib), slug, k) for ib, slug, k in index), default=(0, "", ""))
    best_off, best_score = None, 0.0
    for p in off(desc):
        name = p.get("product_name") or ""
        if "woodstock" not in (p.get("brands") or "").lower():
            continue
        s = jaccard(b, w.base(name))
        if s > best_score:
            best_off, best_score = p, s
    if site[0] >= 0.75:
        verdict = "probable duplicate"
    elif best_score >= 0.75:
        verdict = "probable match"
    else:
        verdict = "unresolved"
    out.append(
        f'"{code}","{desc}",{site[0]:.2f},"{site[1]}",{best_score:.2f},'
        f'"{best_off["code"] if best_off else ""}","{best_off.get("product_name","") if best_off else ""}",'
        f'"{verdict}"'
    )
    print(f"  {code}  site {site[0]:.2f}  off {best_score:.2f}  {verdict}  | {desc}")
    time.sleep(1.0)

(ROOT / "data" / "unresolved.csv").write_text("\n".join(out) + "\n")
print("\nwritten to data/unresolved.csv")