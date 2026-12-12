# ruff: noqa: ANN001, ANN201
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_preflight_snapshots_existing_files():
    text = (ROOT / "ops" / "00_preflight.sh").read_text(encoding="utf-8")
    block = text.split("for f in ", 1)[1].split("; do", 1)[0]
    paths = re.findall(r"src/[\w/]+\.py", block)
    assert paths, "no source paths parsed from the snapshot list"
    missing = [p for p in paths if not (ROOT / p).exists()]
    assert missing == [], f"preflight snapshots non-existent paths: {missing}"
    assert "src/planogram/api/routes.py" in paths
