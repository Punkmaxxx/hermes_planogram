# ruff: noqa
#!/usr/bin/env python3
"""Complete batch 6: fix sync tool (Row factory), blank W427 case-UPC with a
lookup-queue entry. Dry-run by default; --go writes."""
from __future__ import annotations

import csv
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GO = "--go" in sys.argv


def load(rel: str) -> str:
    return (ROOT / rel).read_text()


def save(rel: str, text: str) -> None:
    (ROOT / rel).write_text(text)


print("== sync tool: row factory ==")
t = load("tools/sync_catalogue.py")
if "row_factory" in t:
    print("  skip (already applied): row factory")
else:
    t = t.replace("con = sqlite3.connect(DB)\n",
                  "con = sqlite3.connect(DB)\ncon.row_factory = sqlite3.Row\n", 1)
    t = t.replace('db_rows = {r["code"]: r for r in con.execute(',
                  'db_rows = {r["code"]: dict(r) for r in con.execute(', 1)
    save("tools/sync_catalogue.py", t)
    print("  applied: sqlite3.Row + dict conversion")

print("== W427: blank the case barcode, queue for lookup ==")
cat = ROOT / "data/catalogue.csv"
rows = list(csv.DictReader(cat.open(newline="")))
fields = list(rows[0].keys())
hit = [r for r in rows if r["code"] == "W427"]
if not hit:
    sys.exit("ABORT: W427 not in catalogue — paste the row")
r = hit[0]
print(f"  W427: upc={r['upc']!r} {r['description']!r}")
if r["upc"] == "":
    print("  skip (already applied): W427 blank")
elif r["upc"] == "042563019419":
    print(f"  would set upc='' (documented case barcode; unit UPC unknown)")
    queue = ROOT / "data/lookup_queue.csv"
    new_queue = not queue.exists()
    entry = {"code": "W427", "removed_upc": "042563019419",
             "description": r["description"],
             "reason": "UPC is the 3.68oz - Case barcode per woodstock corpus; "
                       "unit UPC unknown"}
    if not new_queue:
        with queue.open(newline="") as fh:
            existing = list(csv.DictReader(fh))
        if any(e["code"] == "W427" for e in existing):
            new_queue = False
            print("  skip: lookup queue already has W427")
    if GO:
        shutil.copy(cat, cat.with_suffix(".csv.pre-w427"))
        with cat.open("w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=fields, lineterminator="\n")
            w.writeheader()
            for row in rows:
                if row["code"] == "W427":
                    row = {**row, "upc": ""}
                w.writerow(row)
        mode = "w" if new_queue else "a"
        with queue.open(mode, newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=["code", "removed_upc",
                                               "description", "reason"],
                               lineterminator="\n")
            if new_queue:
                w.writeheader()
            w.writerow(entry)
        print(f"  wrote: {cat.name} (backup .pre-w427) + data/lookup_queue.csv")
    else:
        print("  DRY RUN — re-run with --go to write")
else:
    sys.exit(f"ABORT: W427 upc is {r['upc']!r}, expected 042563019419 — paste the row")

print("22_complete_batch6: OK")
