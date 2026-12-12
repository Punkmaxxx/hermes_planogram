# ruff: noqa
#!/usr/bin/env python3
"""Read-only catalogue audit: collisions, entities, brands, formats, UPC validity."""
from __future__ import annotations

import csv
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CAT = ROOT / "data/catalogue.csv"


def rows():
    with CAT.open(newline="") as fh:
        return list(csv.DictReader(fh))


rs = rows()
print(f"== catalogue: {len(rs)} rows ==")

print("\n== 1. W14 / W244 dump (decide the correction collision) ==")
for r in rs:
    if r["code"] in {"W14", "W244"}:
        print(f"  {r['code']}  upc={r['upc']!r}  brand={r['brand']!r}")
        print(f"      desc={r['description']!r}")
        print(f"      cat={r['category']!r} fmt={r['format']!r}"
              f" {r['velocity']}/{r['margin']}")

print("\n== 2. internal UPC collisions in catalogue.csv ==")
by_upc: dict[str, list[dict]] = {}
for r in rs:
    if r["upc"].strip():
        by_upc.setdefault(r["upc"].strip(), []).append(r)
dups = {u: v for u, v in by_upc.items() if len(v) > 1}
if not dups:
    print("  none")
for u, v in sorted(dups.items()):
    print(f"  {u}: " + " | ".join(
        f"{r['code']} {r['description'][:40]!r}" for r in v))

print("\n== 3. the 042563019068 case (Romanesco vs PB Cups) ==")
pat = re.compile(r"romanesco|dark chocolate peanut", re.I)
hits = [r for r in rs if pat.search(r["description"])]
if not hits:
    print("  neither product is in the catalogue")
for r in hits:
    print(f"  {r['code']}  upc={r['upc']!r}  {r['description']!r}")

print("\n== 4. HTML entities in any field ==")
ent = re.compile(r"&(?:#\d+|#x[0-9a-fA-F]+|amp|lt|gt|quot|apos|nbsp);")
bad = [(r["code"], k, m.group(0)) for r in rs for k, v in r.items()
       for m in [ent.search(v or "")] if m]
if not bad:
    print("  none in catalogue.csv")
for code, field, token in bad[:20]:
    print(f"  {code} field={field} token={token}")
print(f"  total affected rows: {len({b[0] for b in bad})}")

print("\n== 5. brand census ==")
for b, n in Counter(r["brand"] for r in rs).most_common():
    print(f"  {n:5}  {b}")

print("\n== 6. Waterloo / brewery strays ==")
brew = re.compile(r"saison|kriek|tripel|lambic|\bale\b|stout|porter|\bIPA\b", re.I)
strays = [r for r in rs if r["brand"] == "Waterloo" or brew.search(r["description"])]
if not strays:
    print("  none")
for r in strays:
    print(f"  {r['code']}  {r['brand']}  {r['description'][:60]!r}")

print("\n== 7. formats not in formats.csv ==")
fmts: set[str] = set()
fp = ROOT / "data/formats.csv"
if fp.exists():
    with fp.open(newline="") as fh:
        fmts = {row["code"] for row in csv.DictReader(fh)}
unknown = sorted({r["format"] for r in rs} - fmts)
if not unknown:
    print("  all catalogue formats resolve")
for f in unknown[:20]:
    codes = [r["code"] for r in rs if r["format"] == f]
    print(f"  {f!r}: {len(codes)} rows, e.g. {codes[:5]}")

print("\n== 8. duplicate (brand, description) rows ==")
seen: dict[tuple[str, str], list[str]] = {}
for r in rs:
    key = (r["brand"].lower(), re.sub(r"\s+", " ", r["description"].lower()))
    seen.setdefault(key, []).append(r["code"])
pairs = {k: v for k, v in seen.items() if len(v) > 1}
if not pairs:
    print("  none")
for k, v in list(pairs.items())[:20]:
    print(f"  {v}: {k[0]} {k[1][:50]!r}")

print("\n== 9. seeded velocity/margin zeros ==")
zv = sum(1 for r in rs if float(r["velocity"] or 0) == 0)
zm = sum(1 for r in rs if float(r["margin"] or 0) == 0)
print(f"  velocity==0: {zv}   margin==0: {zm}")

print("\n== 10. blank UPC rows (the 49) ==")
blank = [r for r in rs if not r["upc"].strip()]
print(f"  {len(blank)} rows; first 10 codes: "
      + ", ".join(r["code"] for r in blank[:10]))

print("\n== done (read-only; nothing was written) ==")
