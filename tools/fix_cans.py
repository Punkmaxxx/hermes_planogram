# ruff: noqa
#!/usr/bin/env python3
"""Normalise every ~15 oz can onto the can15 preset (75x110x75).

Soup, fruit, vegetable and bean cans are all the same object regardless of brand,
but the importers spread them across six formats. Dry run unless --go.
"""
from __future__ import annotations

import argparse
import csv
import re
import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DB, FORMATS = ROOT / "planogram.db", ROOT / "data" / "formats.csv"
CANON = ("can15", 75, 110, 75, 460)

CAN_FMT = {"can15", "can12std", "can16", "can12slim", "canOlive", "can5"}
NOUN = re.compile(
    r"soup|chili|beans?\b|corn|peas?\b|carrots?|tomato|beet|olive|tuna|salmon|"
    r"sardine|peach|pear|pineapple|apricot|cranberr|apple|fruit|vegetable|spinach|"
    r"asparagus|mushroom|pumpkin|squash|potato|mackerel|mussel|anchov|ravioli|"
    r"tortelloni|ketchup|salsa|relish|sauerkraut|pickle",
    re.I,
)


def ensure_preset() -> None:
    code, w, h, d, g = CANON
    with FORMATS.open(newline="") as fh:
        if any(r["code"] == code for r in csv.DictReader(fh)):
            return
    with FORMATS.open("a") as fh:
        fh.write(f"{code},{w},{h},{d},{g}\n")
    print(f"appended {code} preset to formats.csv")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--lo", type=int, default=397, help="min weight in grams")
    ap.add_argument("--hi", type=int, default=460, help="max weight in grams")
    ap.add_argument("--go", action="store_true")
    a = ap.parse_args()

    con = sqlite3.connect(DB)
    rows = con.execute(
        "select id, code, brand, description, category, format, width_mm, height_mm, "
        "depth_mm, weight_g from product where weight_g between ? and ?", (a.lo, a.hi)
    ).fetchall()

    hits = []
    for r in rows:
        pid, code, brand, desc, cat, fmt, w, h, d, g = r
        if (w, h, d) == CANON[1:4]:
            continue
        if fmt in CAN_FMT or NOUN.search(desc or ""):
            hits.append(r)

    print(f"{len(rows)} rows in {a.lo}-{a.hi} g · {len(hits)} to normalise to "
          f"{CANON[1]}x{CANON[2]}x{CANON[3]} mm")
    by_fmt: dict[str, int] = {}
    for _, _, brand, _, _, fmt, w, h, d, _ in hits:
        by_fmt[f"{fmt or '(none)'} {w}x{h}x{d}"] = by_fmt.get(f"{fmt or '(none)'} {w}x{h}x{d}", 0) + 1
    for k, n in sorted(by_fmt.items(), key=lambda kv: -kv[1]):
        print(f"  {n:4d}  {k}")
    for r in hits[:12]:
        print(f"    {r[1]:8s} {r[2][:18]:18s} {r[3][:44]}")

    if not a.go:
        print("\ndry run — re-run with --go")
        return

    ensure_preset()
    con.executemany(
        "update product set format=?, width_mm=?, height_mm=?, depth_mm=? where id=?",
        [(CANON[0], CANON[1], CANON[2], CANON[3], r[0]) for r in hits],
    )
    con.commit()
    bad = con.execute(
        "select count(*) from product where format='can15' and "
        "(width_mm<>75 or height_mm<>110 or depth_mm<>75)"
    ).fetchone()[0]
    total = con.execute("select count(*) from product where format='can15'").fetchone()[0]
    con.close()
    print(f"\nnormalised {len(hits)} rows · can15 now {total}, {bad} off-preset")


main()
