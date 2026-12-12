# ruff: noqa
#!/usr/bin/env python3
"""Format refinements now grounded in formats.csv codes. Dry-run by default."""
from __future__ import annotations

import csv
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GO = "--go" in sys.argv
CAT = ROOT / "data/catalogue.csv"

OVERRIDES = {  # code -> format (moderate confidence, formats.csv codes verified)
    "FD020": "crumb8",    # panko
    "FD021": "crumb15",   # italian bread crumbs
    "FD022": "crumb15",   # original bread crumbs
    "FD079": "pt1",       # mac & cheese cup -> paper tub
    "FD077": "box8",      # kids pasta -> box
}
FVEG_SIZES = [10, 12, 14, 16, 23, 24, 32]
FBAG_SIZES = [8, 10, 12, 16, 23, 24, 32]
SIZE = re.compile(r"(\d+(?:\.\d+)?)\s*oz", re.I)

def nearest(oz: float, sizes: list[int]) -> int:
    return min(sizes, key=lambda s: abs(s - oz))

rows = list(csv.DictReader(CAT.open(newline="")))
fields = list(rows[0].keys())
out, changes = [], []
for r in rows:
    new = dict(r)
    d = r["description"].lower()
    if r["code"] in OVERRIDES:
        new["format"] = OVERRIDES[r["code"]]
    if r["code"].startswith("CAS") and r["format"] == "bagFrozen":
        m = SIZE.search(r["description"])
        if m:
            oz = float(m.group(1))
            if any(k in d for k in ("cauliflower", "corn", "carrot", "vegetable",
                                    "blend", "garden")):
                new["format"] = f"fveg{nearest(oz, FVEG_SIZES)}"
            else:
                new["format"] = f"fbag{nearest(oz, FBAG_SIZES)}"
        # no parseable size -> stay on bagFrozen
    diffs = [k for k in fields if new[k] != r[k]]
    for k in diffs:
        changes.append(f"{r['code']}: {k} {r[k]!r} -> {new[k]!r}")
    out.append(new)

print(f"changes: {len(changes)}")
for c in changes:
    print(f"  {c}")
if not changes:
    sys.exit(0)
if not GO:
    print("DRY RUN — re-run with --go")
    sys.exit(0)
shutil.copy(CAT, CAT.with_suffix(".csv.pre-refine"))
with CAT.open("w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
    w.writeheader()
    w.writerows(out)
print("wrote catalogue.csv")
