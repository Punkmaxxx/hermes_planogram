# ruff: noqa
#!/usr/bin/env python3
"""Post-correction verification: UPC collisions, cross-family duplicate rows,
FD65 pin repair, dedupe candidates. Read-only except the candidates CSV."""
from __future__ import annotations

import csv
import sys
import re
import sqlite3
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from planogram.upc import parse  # noqa: E402

con = sqlite3.connect(ROOT / "planogram.db")
con.row_factory = sqlite3.Row
rows = [dict(r) for r in con.execute(
    "SELECT code, upc, brand, description, category, format FROM product"
    " ORDER BY code")]

print("== 1. FD65 pin repair check ==")
fd65 = next((r for r in rows if r["code"] == "FD65"), None)
if fd65:
    print(f"  FD65 now: upc={fd65['upc']!r} desc={fd65['description']!r}")
    p = parse("10042563606036")   # almond-butter-filled-pretzels case GTIN
    print(f"  case GTIN 10042563606036 parses to: {p.value if p else 'PARSE FAIL'}"
          f"  (this is what the pin should have produced)")

print("\n== 2. duplicate UPCs across the whole catalogue ==")
by_upc: dict[str, list[dict]] = {}
for r in rows:
    if (r["upc"] or "").strip():
        by_upc.setdefault(r["upc"].strip(), []).append(r)
dups = {u: v for u, v in by_upc.items() if len(v) > 1}
print(f"  {len(dups)} duplicated UPCs")
for u, v in sorted(dups.items()):
    print(f"  {u}: " + " | ".join(f"{x['code']} {x['description'][:34]!r}"
                                  for x in v))


def norm(s: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", (s or "").lower()))


print("\n== 3. duplicate (brand, description) rows — dedupe candidates ==")
cands: list[tuple[dict, dict, float]] = []
by_key: dict[tuple, list[dict]] = {}
for r in rows:
    by_key.setdefault((r["brand"], norm(r["description"])), []).append(r)
for (brand, d), group in by_key.items():
    if len(group) < 2:
        continue
    for i in range(len(group)):
        for j in range(i + 1, len(group)):
            a, b = group[i], group[j]
            sim = SequenceMatcher(None, norm(a["description"]),
                                  norm(b["description"])).ratio()
            cands.append((a, b, sim))
            print(f"  {a['code']:8} ~ {b['code']:8} sim={sim:.2f}"
                  f" upc {a['upc']!r} / {b['upc']!r}"
                  f"  {a['description'][:40]!r}")

with (ROOT / "data/dedupe_candidates.csv").open("w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=["keep_code", "drop_code", "similarity",
                                       "upc_a", "upc_b", "description"],
                       lineterminator="\n")
    w.writeheader()
    for a, b, sim in sorted(cands, key=lambda x: -x[2]):
        w.writerow({"keep_code": a["code"], "drop_code": b["code"],
                    "similarity": f"{sim:.2f}", "upc_a": a["upc"],
                    "upc_b": b["upc"], "description": a["description"]})
print(f"\nwrote data/dedupe_candidates.csv ({len(cands)} pairs)")
print("(read-only otherwise; nothing applied)")
