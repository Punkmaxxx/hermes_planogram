# ruff: noqa: ANN001, ANN201
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _junk(root: Path) -> list[str]:
    return sorted(str(p.relative_to(ROOT)) for p in root.rglob("*")
                  if p.is_file() and (".bak" in p.name or p.name.endswith(".pre")))


def test_no_bak_or_pre_copies():
    for root in ("src", "tools"):
        assert _junk(ROOT / root) == [], f"stale copies under {root}/: {_junk(ROOT / root)}"
