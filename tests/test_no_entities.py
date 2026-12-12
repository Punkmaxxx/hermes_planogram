# ruff: noqa: ANN001, ANN201
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"


def test_no_html_entities_in_data_csvs():
    hits = [f"{p.name}:{n}" for p in sorted(DATA.glob("*.csv"))
            for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
            if "&amp;" in line or "&#39;" in line]
    assert hits == [], f"HTML entities remain: {hits[:10]}"
