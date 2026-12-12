#!/usr/bin/env python3
"""ops/110 - unescape HTML entities in the two CSVs that carry them.

data/unresolved.csv (report) and data/woodstock_review.csv (recovery sheet)
hold &amp; and one &#39; from the original scrape. data/catalogue.csv is already
clean, so this only brings the artefacts back in line. Textual replacement, not
a csv rewrite, so quoting and layout are byte-preserved.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FILES = ["data/unresolved.csv", "data/woodstock_review.csv"]
MAP = {"&amp;": "&", "&lt;": "<", "&gt;": ">", "&#39;": "'", "&nbsp;": " "}


def main() -> None:
    for rel in FILES:
        p = ROOT / rel
        text = p.read_text(encoding="utf-8")
        before = sum(text.count(k) for k in MAP)
        if not before:
            print(f"  {rel}: clean (skip)")
            continue
        for k, v in MAP.items():
            text = text.replace(k, v)
        p.write_text(text, encoding="utf-8", newline="")
        print(f"  {rel}: {before} entities unescaped")

    t = ROOT / "tests" / "test_no_entities.py"
    if not t.exists():
        t.write_text('''# ruff: noqa: ANN001, ANN201
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"


def test_no_html_entities_in_data_csvs():
    hits = [f"{p.name}:{n}" for p in sorted(DATA.glob("*.csv"))
            for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
            if "&amp;" in line or "&#39;" in line]
    assert hits == [], f"HTML entities remain: {hits[:10]}"
''', encoding="utf-8", newline="\n")
        print("  guard test: OK (all data/*.csv)")
    print("110_unescape_entities: OK")


if __name__ == "__main__":
    main()
