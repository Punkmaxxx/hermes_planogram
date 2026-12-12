# ruff: noqa
#!/usr/bin/env python3
"""Reclassify the ~15 oz rows a blanket can-sweep flattened.

Only touches rows already on can15 in the 397-460 g band, and only moves them off
it when the description clearly says bag, carton, box, jar or flour. Dry unless --go.
"""
from __future__ import annotations

import argparse
import csv
import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB, FORMATS = ROOT / "planogram.db", ROOT / "data" / "formats.csv"

RULES = [
    (re.compile(r"chip|crisp|popcorn|tortilla|puff|ring|snack|pretzel", re.I), "bagChip12"),
    (re.compile(r"broth|stock|bisque", re.I), "cartonSoup"),
    (re.compile(r"\bsoup\b", re.I), "cartonSoup"),
    (re.compile(r"ravioli|tortelloni|gnocchi", re.I), "fbox12"),
    (re.compile(r"cornbread|muffin mix|pancake|baking mix", re.I), "box14"),
    (re.compile(r"flour|meal\b", re.I), "bagFlour"),
    (re.compile(r"olive|capers", re.I), "jar24"),
    (re.compile(r"ketchup|relish|salsa|sauerkraut|pickle|mustard|aioli|mayo|"
                r"dressing|sauce", re.I), "jar16"),
    (re.compile(r"coconut (milk|cream)", re.I), "can12std"),
]


def dims() -> dict[str, tuple[int, int, int]]:
    out = {}
    for r in csv.DictReader(FORMATS.open(newline="")):
        out[r["code"]] = (int(r["width_mm"]), int(r["height_mm"]), int(r["depth_mm"]))
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lo", type=int, default=397)
    ap.add_argument("--hi", type=int, default=460)
    ap.add_argument("--go", action="store_true")
    a = ap.parse_args()

    table = dims()
    con = sqlite3.connect(DB)
    rows = con.execute(
        "select id, code, brand, description, category, format from product "
        "where format='can15' and weight_g between ? and ?", (a.lo, a.hi)
    ).fetchall()

    changes = []
    for pid, code, brand, desc, cat, fmt in rows:
        for rx, target in RULES:
            if rx.search(desc or ""):
                if target != fmt and target in table:
                    changes.append((pid, code, brand, desc, cat, target, table[target]))
                break

    print(f"{len(rows)} rows on can15 in band · {len(changes)} to reclassify")
    for pid, code, brand, desc, cat, target, d in changes[:20]:
        print(f"  {code:8s} {brand[:16]:16s} {desc[:40]:40s} -> {target} {d[0]}x{d[1]}x{d[2]}")
    if len(changes) > 20:
        print(f"  … {len(changes) - 20} more")

    if not a.go:
        print("\ndry run — re-run with --go")
        return
    con.executemany(
        "update product set format=?, width_mm=?, height_mm=?, depth_mm=? where id=?",
        [(t, d[0], d[1], d[2], pid) for pid, _, _, _, _, t, d in changes],
    )
    con.commit()
    for f, n in con.execute(
        "select format, count(*) from product where format like 'can%' or "
        "format in ('bagChip12','cartonSoup','fbox12','box14','bagFlour','jar16','jar24') "
        "group by 1 order by 2 desc"
    ):
        print(f"  {f:12s} {n}")
    con.close()


main()
