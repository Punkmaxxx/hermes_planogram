# ruff: noqa
#!/usr/bin/env python3
"""FD audit v3: dedupe candidates by value, pr-gap 0.05, single-token and
pack-count descriptions deferred, known rejects held out. --go appends."""
from __future__ import annotations

import csv
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from planogram.upc import parse  # noqa: E402

GO = "--go" in sys.argv
BASE = "https://www.fielddayproducts.com"
TOK = re.compile(r"[a-z0-9]+")
BRACK = re.compile(r"\[[^\]]*\]")
PIN = {"FD113": "042563605704",   # crunchy ALMOND butter unit
       "FD66": "042563600655"}    # mini twist (not skinny stick)
REJECT = {"FD221", "FD086"}   # butter/12 and baked-classic: desc too mangled
SKIP = {"FD128"}              # maple syrup: size decision still pending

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
rows = [dict(r) for r in con.execute(
    "SELECT code, upc, description FROM product WHERE brand = 'Field Day'"
    " ORDER BY code")]

fills, ambiguous, unresolved = [], [], []
for r in rows:
    code = r["code"]
    if code in SKIP or code in REJECT:
        continue
    desc = BRACK.sub(" ", r["description"] or "").strip()
    dtoks = set(TOK.findall(desc.lower()))
    if len(dtoks) < 2:                      # single-token descs: manual
        unresolved.append(f"{code} '{desc}' (description too thin)")
        continue
    upc = (r["upc"] or "").strip()
    p = parse(upc) if upc.isdigit() else None
    url = by_upc.get(PIN[code], "") if code in PIN else (
        by_upc.get(p.value) if p else None)
    how = "pinned" if code in PIN else "upc-exact"
    if url is not None:
        sm = re.search(r"product\.([a-z0-9-]+)-\d{8,14}\.html$", url)
        stoks = set(TOK.findall(sm.group(1))) if sm else set()
        if len(dtoks & stoks) / max(1, len(dtoks)) < 0.5:
            url, how = None, "upc-mismatch"
    if url is None:
        scored = {}
        for stoks, val, u in by_name:
            if val.startswith("100") is False or True:
                pass
            inter = len(dtoks & stoks)
            c = inter / max(1, len(dtoks))
            if c >= 0.8:
                pr = inter / max(1, len(stoks))
                scored.setdefault(val, (c, pr, u))
        if not scored:
            unresolved.append(f"{code} '{desc}' (no candidate >= 0.8)")
            continue
        ranked = sorted(scored.items(), key=lambda kv: (-kv[1][0], -kv[1][1]))
        best_c, best_pr = ranked[0][1][0], ranked[0][1][1]
        near = [kv for kv in ranked if kv[1][0] >= best_c - 0.01]
        if len(near) > 1 and near[1][1][1] > best_pr - 0.05:
            ambiguous.append(f"{code} '{desc[:34]}': "
                             + ", ".join(f"{kv[0]}" for kv in near[:4]))
            continue
        val, (c, pr, u) = ranked[0][0], ranked[0][1]
        fills.append((code, val, f"name-match (was {upc!r})"))
    elif url is not None:
        sv = re.search(r"-(\d{8,14})\.html$", url)
        sv = parse(sv.group(1)) if sv else None
        if sv and sv.value != upc:
            fills.append((code, sv.value, f"{how} corrected (was {upc!r})"))

print(f"clean fills: {len(fills)}   ambiguous: {len(ambiguous)}   "
      f"unresolved: {len(unresolved)}\n")
for f in fills:
    print(f"  FILL  {f[0]:8} -> {f[1]}   ({f[2]})")
print()
for a in ambiguous:
    print(f"  AMBIG {a}")
print()
for u in unresolved:
    print(f"  DEFER {u}")

if GO and fills:
    dispo = ROOT / "data/disposition.csv"
    with dispo.open(newline="") as fh:
        existing = list(csv.DictReader(fh))
    have = {(r["code"], r["action"]) for r in existing}
    added = []
    for code, val, why in fills:
        if (code, "upc") in have:
            continue
        added.append({"code": code, "action": "upc", "new_brand": "",
                      "new_category": "", "new_upc": val,
                      "reason": f"fielddayproducts.com slug [{why}]",
                      "source": "fielddayproducts.com sitemap"})
    if added:
        with dispo.open("a", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(existing[0].keys()),
                               lineterminator="\n")
            w.writerows(added)
        print(f"\n  appended {len(added)} dispositions")
print("70_fd_audit3: OK")
