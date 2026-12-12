# ruff: noqa
#!/usr/bin/env python3
"""Copy sprites from pruned duplicate codes onto a row that survived the dedupe.

The dedupe sometimes kept the lexically lower code rather than the one carrying
art, leaving a sprite on a dead code while a live row has none. Descriptions and
brands come from the pre-dedupe backup, and both must match: padding alone is
wrong because the 2-digit and 3-digit series are different products, and text
alone is wrong because two brands sell near-identical almond butter.

Dry run by default, --go to copy.
"""

from __future__ import annotations

import re
import shutil
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPRITES = ROOT / "web" / "sprites"
BACKUP = ROOT / "planogram.db.pre-upc"
GO = "--go" in sys.argv
NOISE = re.compile(r"\b(\d+(\.\d+)?\s*(oz|lb|lbs|fl|ct|pack)|woodstock|organic|the)\b")


def tokens(text: str) -> set[str]:
    return {t for t in re.split(r"[^a-z]+", NOISE.sub(" ", (text or "").lower())) if len(t) > 2}


def score(a: str, b: str) -> float:
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / len(ta | tb)


def main() -> int:
    if not BACKUP.is_file():
        print(f"no {BACKUP.name}; nothing to match against")
        return 1

    files = {p.stem for p in SPRITES.glob("*.webp")}
    db = sqlite3.connect(ROOT / "planogram.db")
    products = {r[0]: (r[1] or "", r[2] or "")
                for r in db.execute("select code, description, brand from product")}
    old = {r[0]: (r[1] or "", r[2] or "")
           for r in sqlite3.connect(BACKUP).execute("select code, description, brand from product")}

    adopted: list[tuple[str, str, float]] = []
    dead: list[str] = []
    for stem in sorted(files - set(products)):
        desc, brand = old.get(stem, ("", ""))
        best, best_score = None, 0.0
        for code, (pdesc, pbrand) in products.items():
            if code in files or pbrand != brand:
                continue
            s = score(desc, pdesc)
            if s > best_score:
                best, best_score = code, s
        if best is not None and best_score >= 0.85:
            adopted.append((stem, best, best_score))
        else:
            dead.append(stem)

    print(f"adoptable {len(adopted)}  still orphan {len(dead)}")
    for stem, target, s in adopted:
        print(f"  {stem} -> {target}  ({s:.2f})  {products[target][0][:50]}")
    if dead:
        print(f"\nstill orphan {len(dead)} (first 15):")
        for stem in dead[:15]:
            print(f"  {stem}")

    if not GO:
        print("\ndry run - rerun with --go")
        return 0

    for stem, target, _s in adopted:
        shutil.copy2(SPRITES / f"{stem}.webp", SPRITES / f"{target}.webp")
    print(f"\nadopted {len(adopted)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
