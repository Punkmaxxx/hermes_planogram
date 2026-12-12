# ruff: noqa
#!/usr/bin/env python3
"""Remap fveg/fbag (not in formats.csv) to the existing bagFrozen preset.
Dry-run by default; --go writes."""
from __future__ import annotations

import csv
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GO = "--go" in sys.argv
CAT = ROOT / "data/catalogue.csv"

rows = list(csv.DictReader(CAT.open(newline="")))
fields = list(rows[0].keys())
out, changed = [], []
for r in rows:
    new = dict(r)
    if new["format"] in {"fveg", "fbag"}:
        new["format"] = "bagFrozen"
        changed.append(f"{r['code']}: format {r['format']!r} -> 'bagFrozen'")
    out.append(new)
print(f"remaps: {len(changed)}")
for c in changed:
    print(f"  {c}")
if not changed:
    sys.exit(0)
if not GO:
    print("DRY RUN — re-run with --go")
    sys.exit(0)
shutil.copy(CAT, CAT.with_suffix(".csv.pre-frozen"))
with CAT.open("w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    w.writerows(out)
print("wrote catalogue.csv")
