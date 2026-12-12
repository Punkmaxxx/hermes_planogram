# ruff: noqa
#!/usr/bin/env python3
"""Track A: fetch each blank-UPC product's stored source_url, extract JSON-LD
GTINs, validate through upc.parse. Read-only report."""
from __future__ import annotations

import json
import re
import sqlite3
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from planogram.upc import parse  # noqa: E402

UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/126 Safari/537.36")
LD = re.compile(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>',
                re.S | re.I)


def harvest(node, out: list) -> None:
    if isinstance(node, dict):
        t = node.get("@type", "")
        types = t if isinstance(t, list) else [t]
        if any("Product" in str(x) for x in types):
            for k in ("gtin13", "gtin12", "gtin8", "gtin14", "gtin"):
                if node.get(k):
                    out.append(str(node[k]))
        for v in node.values():
            harvest(v, out)
    elif isinstance(node, list):
        for x in node:
            harvest(x, out)


con = sqlite3.connect(ROOT / "planogram.db")
con.row_factory = sqlite3.Row
rows = con.execute(
    "SELECT code, brand, description, source_url FROM product"
    " WHERE (upc IS NULL OR upc = '') AND source_url IS NOT NULL"
    " AND source_url != '' ORDER BY code").fetchall()
print(f"{len(rows)} blank rows carrying a source_url\n", flush=True)

for r in rows:
    print(f"[{r['code']}] {r['description'][:56]}", flush=True)
    try:
        req = urllib.request.Request(r["source_url"].strip(),
                                     headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=25) as resp:
            html = resp.read().decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001
        print(f"    FETCH FAIL: {exc}", flush=True)
        time.sleep(1.5)
        continue
    found: list[str] = []
    for m in LD.finditer(html):
        try:
            harvest(json.loads(m.group(1).strip()), found)
        except Exception:  # noqa: BLE001
            continue
    seen: list[str] = []
    for g in found:
        g = g.strip()
        if g.isdigit() and g not in seen:
            p = parse(g)
            seen.append(f"{g} -> {p.value if p else 'INVALID'}")
    if seen:
        for s in seen[:5]:
            print(f"    {s}", flush=True)
    else:
        print("    (no JSON-LD GTIN on page)", flush=True)
    time.sleep(1.5)

print("\n(read-only; nothing was written)")
