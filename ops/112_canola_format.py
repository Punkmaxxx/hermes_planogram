#!/usr/bin/env python3
"""ops/112 - FD313 canola oil is bottled, not canned.

can28 is a squat 88x125 can; a 28 oz oil is a bottle. bottle32 (75x290x75) is
the nearest preset and errs tall, which is the safe direction for a band.
Also corrects the README row count to the measured 1,952.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

OLD_ROW = "FD313,17857161,Field Day,Canola,Canned Goods,can28,19.2,0.289"
NEW_ROW = "FD313,17857161,Field Day,Canola,Canned Goods,bottle32,19.2,0.289"
README_OLD = "The catalogue covers 1,953 products"
README_NEW = "The catalogue covers 1,952 products"


def abort(msg: str) -> None:
    print(f"ABORT: {msg}")
    sys.exit(1)


def main() -> None:
    p = ROOT / "data" / "catalogue.csv"
    text = p.read_text(encoding="utf-8")
    if NEW_ROW in text:
        print("  FD313: already bottle32 (skip)")
    else:
        if text.count(OLD_ROW) != 1:
            abort(f"expected 1 FD313 row, found {text.count(OLD_ROW)}")
        p.write_text(text.replace(OLD_ROW, NEW_ROW, 1), encoding="utf-8", newline="")
        print("  FD313: can28 -> bottle32")

    r = ROOT / "README.md"
    rt = r.read_text(encoding="utf-8")
    if README_NEW in rt:
        print("  README row count: already 1,952 (skip)")
    elif README_OLD in rt:
        r.write_text(rt.replace(README_OLD, README_NEW, 1), encoding="utf-8", newline="\n")
        print("  README row count: 1,953 -> 1,952")
    else:
        print("  README row count: anchor absent (skip)")

    t = ROOT / "tests" / "test_catalogue_formats.py"
    if not t.exists():
        t.write_text('''# ruff: noqa: ANN001, ANN201
import csv
from pathlib import Path

CAT = Path(__file__).resolve().parents[1] / "data" / "catalogue.csv"


def _row(code):
    with CAT.open(newline="") as fh:
        return next(r for r in csv.DictReader(fh) if r["code"] == code)


def test_canola_oil_is_a_bottle_not_a_can():
    assert _row("FD313")["format"] == "bottle32"
''', encoding="utf-8", newline="\n")
        print("  format test: OK")
    print("112_canola_format: OK")


if __name__ == "__main__":
    main()
