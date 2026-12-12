# ruff: noqa
#!/usr/bin/env python3
"""Upsert data/catalogue.csv into planogram.db. Dry-run by default; --go writes.

- inserts codes missing from the DB (verified = 0)
- updates existing rows where a CSV-driven field differs
- reports DB-only codes (in DB, not in CSV) with placement counts;
  --prune-orphans deletes those with zero placements
"""
from __future__ import annotations

import csv
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "planogram.db"
GO = "--go" in sys.argv
PRUNE = "--prune-orphans" in sys.argv

con = sqlite3.connect(DB)
con.row_factory = sqlite3.Row
cols = [r[1] for r in con.execute("PRAGMA table_info(product)")]

fmt: dict[str, tuple[int, int, int, int]] = {}
with (ROOT / "data/formats.csv").open(newline="") as fh:
    for row in csv.DictReader(fh):
        fmt[row["code"]] = (int(row["width_mm"]), int(row["height_mm"]),
                            int(row["depth_mm"]), int(row["weight_g"]))

with (ROOT / "data/catalogue.csv").open(newline="") as fh:
    cat = {r["code"]: r for r in csv.DictReader(fh)}

db_rows = {r["code"]: dict(r) for r in con.execute(
    f"SELECT {','.join(cols)} FROM product")}
inserts, updates = [], []
for code, r in cat.items():
    if r["format"] not in fmt:
        print(f"SKIP {code}: unknown format {r['format']!r}")
        continue
    want = {"upc": r["upc"].strip(), "brand": r["brand"], "description": r["description"],
            "category": r["category"], "format": r["format"],
            # dims are measured data managed outside the sync
            "velocity": float(r["velocity"] or 0), "margin": float(r["margin"] or 0)}
    if code not in db_rows:
        # new rows need dims to satisfy NOT NULL; updates stay dims-free
        w, h, d, wt = fmt[r['format']]
        inserts.append((code, {**want, 'width_mm': w, 'height_mm': h,
                                'depth_mm': d, 'weight_g': wt}))
        continue
    have = db_rows[code]
    diff = {k: v for k, v in want.items() if have.get(k) != v}
    if diff:
        updates.append((code, have["id"], diff))

print(f"catalogue {len(cat)} | db {len(db_rows)} | inserts {len(inserts)} "
      f"| updates {len(updates)}")
for code, _id, diff in updates[:30]:
    print(f"  UPDATE {code}: " + ", ".join(f"{k} {have_v!r}->{v!r}"
          for k, v in diff.items()
          for have_v in [dict(db_rows[code]).get(k)]))
orphans = sorted(set(db_rows) - set(cat))
if orphans:
    counts = dict(con.execute(
        "SELECT product_id, COUNT(*) FROM placement GROUP BY product_id"))
    print(f"DB-only codes: {len(orphans)}")
    for code in orphans[:40]:
        pid = db_rows[code]["id"]
        n = counts.get(pid, 0)
        print(f"  ORPHAN {code} {db_rows[code]['description'][:40]!r}"
              f" placements={n}")

if not GO:
    print("\nDRY RUN — re-run with --go to write")
    sys.exit(0)

for code, want in inserts:
    row = {"code": code, "verified": 0, "source_url": "", **want}
    keys = ",".join(row)
    qs = ",".join("?" for _ in row)
    con.execute(f"INSERT INTO product ({keys}) VALUES ({qs})", tuple(row.values()))
for _code, _id, diff in updates:
    sets = ",".join(f"{k} = ?" for k in diff)
    con.execute(f"UPDATE product SET {sets} WHERE id = ?",
                (*diff.values(), _id))
if PRUNE:
    for code in orphans:
        pid = db_rows[code]["id"]
        n = counts.get(pid, 0)
        if n == 0:
            con.execute("DELETE FROM product WHERE id = ?", (pid,))
            print(f"  pruned orphan {code}")
        else:
            print(f"  KEPT orphan {code} (has {n} placements)")
con.commit()
print("written")
