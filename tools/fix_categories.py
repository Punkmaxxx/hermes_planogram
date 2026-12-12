# ruff: noqa
"""Move dry goods and tofu out of the catch-all Beverages category."""
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GO = "--go" in sys.argv

BEV_BRANDS = {"Liquid Death", "La Croix", "Waterloo", "Nixie"}

RULES = [
    ("tofu", "Grocery"),
    ("granola", "Cereal"),
    ("cereal", "Cereal"),
    ("lentil", "Rice & Grains"),
    ("flour", "Baking"),
]


def main() -> int:
    db = sqlite3.connect(ROOT / "planogram.db")
    rows = db.execute("select id, code, description, brand from product "
                      "where category = 'Beverages'").fetchall()
    moves = []
    for pid, code, desc, brand in rows:
        if brand in BEV_BRANDS:
            continue
        d = (desc or "").lower()
        for needle, cat in RULES:
            if needle in d:
                moves.append((cat, pid, code, needle))
                break
    for cat, _pid, code, needle in moves:
        print(f"  {code:8} {needle:8} -> {cat}")
    print(f"{len(moves)} of {len(rows)} Beverages rows to recategorise")
    if GO and moves:
        db.executemany("update product set category=? where id=?",
                       [(c, p) for c, p, _c, _n in moves])
        db.commit()
        print("applied")
    elif not GO:
        print("dry run - rerun with --go")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
