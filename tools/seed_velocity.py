# ruff: noqa
"""Seed velocity (units/wk) and margin from category and brand shape.

Deterministic: the per-product spread comes from an md5 of the code, so
re-imports keep the same numbers instead of reshuffling the plan.
Dry run by default, --go to write.
"""
from __future__ import annotations

import hashlib
import sqlite3
import sys
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GO = "--go" in sys.argv

# category -> (base units/wk, spread)
VEL = {
    "beverage": (22, 23), "snacks": (18, 20), "canned": (12, 16),
    "salsa": (8, 12), "cereal": (8, 12), "cracker": (7, 11), "cookie": (7, 11),
    "frozen meal": (6, 9), "frozen veg": (6, 8), "soup": (6, 9),
    "pasta sauce": (7, 8), "pasta": (5, 9), "nut butter": (5, 7),
    "condiment": (4, 8), "household": (4, 8), "baking": (3, 7),
    "spice": (3, 6), "preserve": (4, 6), "nut": (5, 7), "fruit": (5, 8),
    "confection": (6, 9), "default": (4, 7),
}
MARGIN = {
    "spice": .45, "household": .38, "cracker": .35, "cookie": .35,
    "condiment": .34, "salsa": .34, "pasta sauce": .32, "snacks": .32,
    "baking": .30, "cereal": .30, "beverage": .30, "nut butter": .30,
    "pasta": .30, "canned": .28, "frozen meal": .28, "frozen veg": .28,
    "soup": .28, "default": .30,
}
BRAND = {
    "Field Day": 1.30, "Woodstock": 1.10, "Amy's": 1.20, "Annie's": 1.05,
    "Cascadian Farm": .95, "Bob's Red Mill": .95, "King Arthur": .90,
    "Late July": .90, "Kettle Chips": .95, "Boulder Canyon": .85,
    "Simple Mills": .85, "Back to Nature": .85, "Tate's Bake Shop": .80,
    "Mi Nina": .70, "Arrowhead Mills": .75, "Native Forest": .70,
    "Patagonia Provisions": .55, "Flackers": .55, "Humble Chips": .55,
    "The Good Crisp Company": .60, "Lesser Evil": .65, "Boom Chicka Pop": .70,
    "Rao's": .85, "Pacific Foods": .85, "Liquid Death": .95, "La Croix": .95,
    "Waterloo": .90, "Nixie": .70, "Boulder": .85,
}


def cat_key(c: str) -> str:
    c = (c or "").lower()
    if c.startswith("frozen"):
        if "meal" in c or "entree" in c or "pizza" in c:
            return "frozen meal"
        return "frozen veg"
    for k in ("beverage", "snack", "salsa", "cereal", "cracker", "cookie",
              "soup", "pasta sauce", "pasta", "nut butter", "condiment",
              "household", "baking", "spice", "preserve", "nut", "fruit",
              "confection", "canned"):
        if k in c:
            return "snacks" if k == "snack" else k
    return "default"


def frac(code: str, salt: str) -> float:
    d = hashlib.md5(f"{salt}:{code}".encode()).digest()
    return int.from_bytes(d[:4], "big") / 0xFFFFFFFF


def main() -> int:
    db = sqlite3.connect(ROOT / "planogram.db")
    db.row_factory = sqlite3.Row
    rows = db.execute("select id, code, brand, category, description from product "
                      "where brand != 'Gap'").fetchall()

    plan = []
    for r in rows:
        k = cat_key(r["category"])
        base, span = VEL.get(k, VEL["default"])
        mult = BRAND.get(r["brand"], .80)
        v = (base + span * frac(r["code"], "v")) * mult
        m = MARGIN.get(k, MARGIN["default"]) * (0.88 + 0.24 * frac(r["code"], "m"))
        plan.append((r["id"], r["code"], round(v, 1), round(m, 3), k))

    vs = [p[2] for p in plan]
    print(f"rows: {len(plan)}  velocity min {min(vs):.1f}  median "
          f"{statistics.median(vs):.1f}  max {max(vs):.1f}")
    print(">=25/wk (3 facings):", sum(1 for v in vs if v >= 25))
    print(">=15/wk (2 facings):", sum(1 for v in vs if 15 <= v < 25))
    print("under 15 (1 facing):", sum(1 for v in vs if v < 15))
    print("\nfastest:")
    for p in sorted(plan, key=lambda x: -x[2])[:10]:
        print(f"  {p[1]:8} {p[2]:6.1f}/wk  m{p[3]:.2f}  {p[4]}")
    print("\nslowest:")
    for p in sorted(plan, key=lambda x: x[2])[:6]:
        print(f"  {p[1]:8} {p[2]:6.1f}/wk  m{p[3]:.2f}  {p[4]}")

    if GO:
        db.executemany("update product set velocity=?, margin=? where id=?",
                       [(p[2], p[3], p[0]) for p in plan])
        db.commit()
        print("\napplied", len(plan))
    else:
        print("\ndry run - rerun with --go")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
