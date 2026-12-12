#!/usr/bin/env python3
"""ops/104 - preflight snapshots the wrong routes path.

00_preflight.sh copies src/planogram/routes.py, which does not exist; the
[ -f ] guard swallowed it, so routes.py has never been in the snapshot. Points
at api/routes.py and adds api/errors.py.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

OLD = """for f in src/planogram/models.py src/planogram/errors.py src/planogram/geometry.py \\
         src/planogram/rules.py src/planogram/repo.py src/planogram/main.py \\
         src/planogram/units.py src/planogram/schemas.py src/planogram/routes.py \\
         src/planogram/autofill.py src/planogram/export.py src/planogram/seed.py \\
         src/planogram/config.py src/planogram/upc.py tests/conftest.py \\
         pyproject.toml requirements.txt requirements-dev.txt; do"""
NEW = """for f in src/planogram/models.py src/planogram/errors.py src/planogram/geometry.py \\
         src/planogram/rules.py src/planogram/repo.py src/planogram/main.py \\
         src/planogram/units.py src/planogram/schemas.py src/planogram/api/routes.py \\
         src/planogram/api/errors.py src/planogram/autofill.py src/planogram/export.py \\
         src/planogram/seed.py src/planogram/config.py src/planogram/upc.py \\
         tests/conftest.py pyproject.toml requirements.txt requirements-dev.txt; do"""


def abort(msg: str) -> None:
    print(f"ABORT: {msg}")
    sys.exit(1)


def main() -> None:
    p = ROOT / "ops" / "00_preflight.sh"
    text = p.read_text(encoding="utf-8")
    if NEW in text:
        print("  preflight snapshot list: already correct (skip)")
    else:
        if text.count(OLD) != 1:
            abort(f"expected 1 snapshot list, found {text.count(OLD)}")
        p.write_text(text.replace(OLD, NEW, 1), encoding="utf-8", newline="\n")
        print("  preflight snapshot list: OK (api/routes.py, api/errors.py)")

    t = ROOT / "tests" / "test_ops_snapshot.py"
    if t.exists():
        print("  snapshot test: already present (skip)")
        return
    t.write_text('''# ruff: noqa: ANN001, ANN201
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_preflight_snapshots_existing_files():
    text = (ROOT / "ops" / "00_preflight.sh").read_text(encoding="utf-8")
    block = text.split("for f in ", 1)[1].split("; do", 1)[0]
    paths = re.findall(r"src/[\\w/]+\\.py", block)
    assert paths, "no source paths parsed from the snapshot list"
    missing = [p for p in paths if not (ROOT / p).exists()]
    assert missing == [], f"preflight snapshots non-existent paths: {missing}"
    assert "src/planogram/api/routes.py" in paths
''', encoding="utf-8", newline="\n")
    print("  snapshot test: OK")


if __name__ == "__main__":
    main()
