# ruff: noqa: ANN001, ANN201
import csv
from pathlib import Path

CAT = Path(__file__).resolve().parents[1] / "data" / "catalogue.csv"


def _row(code: str) -> dict[str, str]:
    with CAT.open(newline="") as fh:
        return next(r for r in csv.DictReader(fh) if r["code"] == code)


def test_canola_oil_is_a_bottle_not_a_can():
    assert _row("FD313")["format"] == "bottle32"
