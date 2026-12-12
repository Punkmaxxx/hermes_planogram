# ruff: noqa
#!/usr/bin/env python3
"""FD audit v2: bracket-clean matching; containment >= 0.8 decides, precision
breaks near-ties (gap 0.1); true ambiguities listed. Report only."""
from __future__ import annotations

import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from planogram.upc import parse  # noqa: E402

BASE = "https://www.fielddayproducts.com"
TOK = re.compile(r"[a-z0-9]+")
BRACK = re.compile(r"\[[^\]]*\]")
sitemap = (ROOT / ".audit/fd_sitemap.txt").read_text(errors="replace")
urls = [u if u.startswith("http") else BASE + u
        for u in re.findall(r"/our-products/product\.[^<\s]+\.html", sitemap)]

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

con = sqlite3.connect(ROOT / "planogram.db")
con.row_factory = sqlite3.Row
match, ambiguous, none = 0, [], []
for r in con.execute("SELECT code, upc, description FROM product"
                     " WHERE brand = 'Field Day' ORDER BY code"):
    desc = BRACK.sub(" ", r["description"] or "").strip()
    dtoks = set(TOK.findall(desc.lower()))
    upc = (r["upc"] or "").strip()
    p = parse(upc) if upc.isdigit() else None
    url = by_upc.get(p.value) if p else None
    how = "upc-exact"
    if url is not None:
        sm = re.search(r"product\.([a-z0-9-]+)-\d{8,14}\.html$", url)
        stoks = set(TOK.findall(sm.group(1))) if sm else set()
        if len(dtoks & stoks) / max(1, len(dtoks)) < 0.5:
            url, how = None, "upc-mismatch"
    if url is None:
        scored = []
        for stoks, val, u in by_name:
            c = len(dtoks & stoks) / max(1, len(dtoks))
            if c >= 0.8:
                pr = len(dtoks & stoks) / max(1, len(stoks))
                scored.append((c, pr, val, u))
        if not scored:
            none.append(r["code"])
            print(f"  UNRESOLVED {r['code']} {desc[:44]!r} upc={upc!r}", flush=True)
            continue
        scored.sort(key=lambda x: (-x[0], -x[1]))
        best_c, best_pr, val, u = scored[0]
        near = [x for x in scored if x[0] >= best_c - 0.01]
        if len(near) > 1 and (near[1][1] > best_pr - 0.1):
            ambiguous.append(f"{r['code']} {desc[:36]!r}: "
                             + ", ".join(f"{x[2]}" for x in near[:4]))
            print(f"  AMBIGUOUS  {r['code']} {desc[:36]!r} -> {ambiguous[-1]}", flush=True)
            continue
        print(f"  MATCH      {r['code']} {desc[:36]!r} -> {val}"
              f"  (was {upc!r})", flush=True)
        match += 1
    else:
        match += 1
print(f"\nverified: {match}   ambiguous: {len(ambiguous)}   unresolved: {len(none)}")
