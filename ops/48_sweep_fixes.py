# ruff: noqa
#!/usr/bin/env python3
"""Sweep fixes: PCF001 category, soda/baking-soda formats, LD032, plus the
Kettle&Fire-6 full-row diagnostic. Dry-run by default; --go writes."""
from __future__ import annotations

import csv
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GO = "--go" in sys.argv
CAT = ROOT / "data/catalogue.csv"

FIXES = {
    "PCF001": {"category": "Personal Care"},
    "FD037": {"format": "can12std"}, "FD038": {"format": "can12std"},
    "FD039": {"format": "can12std"},
    "LD032": {"format": "soda12"},
    "BRM115": {"format": "box16"}, "FD96": {"format": "box16"},
}

rows = list(csv.DictReader(CAT.open(newline="")))
fields = list(rows[0].keys())

print("== Kettle&Fire-6 full rows (decide: mis-brand or wording) ==")
for r in rows:
    if r["code"] in {"AM046", "FD015", "FD083", "FD54", "RA027", "W227"}:
        print(f"  {r['code']} brand={r['brand']!r} fmt={r['format']!r}")
        print(f"    desc={r['description']!r}")

changes = []
out = []
for r in rows:
    new = dict(r)
    f = FIXES.get(r["code"], {})
    for k, v in f.items():
        if new[k] != v:
            changes.append(f"{r['code']}: {k} {r[k]!r} -> {v!r}")
            new[k] = v
    out.append(new)

print(f"\n== {len(changes)} fixes ==")
for c in changes:
    print(f"  {c}")
if not changes:
    sys.exit(0)
if not GO:
    print("\nDRY RUN — re-run with --go")
    sys.exit(0)
shutil.copy(CAT, CAT.with_suffix(".csv.pre-sweep2"))
with CAT.open("w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    w.writerows(out)
print("wrote catalogue.csv")
