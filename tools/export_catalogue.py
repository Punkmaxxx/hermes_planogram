# ruff: noqa
#!/usr/bin/env python3
"""Export the product table back over data/catalogue.csv.

The CSV is what a fresh clone seeds from, so it must hold exactly what the DB
holds, empty barcodes included. Writes to a temp file and only replaces the real
one once the row count and every format code check out.
"""

from __future__ import annotations

import csv
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HEADER = ["code", "upc", "brand", "description", "category", "format", "velocity", "margin"]
GO = "--go" in sys.argv


def main() -> int:
    db = sqlite3.connect(ROOT / "planogram.db")
    total = db.execute("select count(*) from product").fetchone()[0]
    rows = db.execute(
        "select code, upc, brand, description, category, format, velocity, margin "
        "from product order by code").fetchall()

    with (ROOT / "data" / "formats.csv").open(newline="") as fh:
        known = {r["code"] for r in csv.DictReader(fh)}
    missing = sorted({r[5] for r in rows if r[5] not in known})
    blank = sum(1 for r in rows if not r[1])

    print(f"rows {len(rows)} of {total}  blank upc {blank}  formats not in formats.csv {len(missing)}")
    for code in missing[:20]:
        print(f"  unknown format {code!r}")

    if len(rows) != total:
        print("ABORT: row count mismatch")
        return 1
    if missing:
        print("ABORT: unknown formats would not survive a reseed")
        return 1
    if not GO:
        print("dry run - rerun with --go")
        return 0

    target = ROOT / "data" / "catalogue.csv"
    temp = target.with_suffix(".csv.tmp")
    with temp.open("w", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(HEADER)
        writer.writerows(rows)
    temp.replace(target)
    print(f"wrote {target}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
