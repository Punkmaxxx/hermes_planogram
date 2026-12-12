# ruff: noqa
#!/usr/bin/env python3
"""Fix the AMBIGUOUS-printer tuple arity (3, not 4); verify the AHM purge."""
from __future__ import annotations

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

p = ROOT / "ops/59_fd_fix.py"
t = p.read_text()
OLD = "for _s, v, u, _t in top[:3]"
NEW = "for _sc, v, u in top[:3]"
if NEW in t:
    print("  skip: arity already fixed")
elif OLD in t:
    p.write_text(t.replace(OLD, NEW, 1))
    print("  applied: AMBIGUOUS printer arity")
else:
    print("  WARN: unpack anchor not found — paste ops/59_fd_fix.py around line 109")

dispo = ROOT / "data/disposition.csv"
with dispo.open(newline="") as fh:
    rows = list(csv.DictReader(fh))
stale = [r for r in rows if r["code"] in {"AHM033", "AHM034", "AHM035",
                                          "AHM036", "AHM037"}]
if stale:
    rows = [r for r in rows if r not in stale]
    with dispo.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()),
                           lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    print(f"  removed {len(stale)} stale AHM removal rows")
else:
    print("  verified: no stale AHM rows in dispositions")
print(f"  dispositions: {len(rows)} rows")
print("61_arity_fix: OK")
