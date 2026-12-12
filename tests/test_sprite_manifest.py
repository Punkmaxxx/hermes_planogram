"""Serve every matching catalogue sprite and no stale manifest entries."""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_manifest_matches_catalogue_files() -> None:
    with (ROOT / "data" / "catalogue.csv").open(newline="", encoding="utf-8") as fh:
        codes = {row["code"] for row in csv.DictReader(fh)}
    sprites = ROOT / "web" / "sprites"
    expected = sorted(codes & {path.stem for path in sprites.glob("*.webp")})
    manifest = json.loads((sprites / "_manifest.json").read_text(encoding="utf-8"))

    assert manifest == expected