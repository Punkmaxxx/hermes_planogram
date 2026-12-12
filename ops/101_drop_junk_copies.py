#!/usr/bin/env python3
"""ops/101 - delete the *.bak / *.pre copies under src/planogram.

Eleven editor fossils, none imported. A guard test keeps them from returning.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DOOMED = [
    "src/planogram/autofill.py.bak", "src/planogram/autofill.py.bak1796262622",
    "src/planogram/autofill.py.pre", "src/planogram/config.py.bak",
    "src/planogram/main.py.pre", "src/planogram/models.py.bak",
    "src/planogram/models.py.pre", "src/planogram/rules.py.bak",
    "src/planogram/schemas.py.bak", "src/planogram/schemas.py.bak2",
    "src/planogram/seed.py.bak",
]


def main() -> None:
    gone = 0
    for rel in DOOMED:
        p = ROOT / rel
        if not p.exists():
            continue
        subprocess.run(["git", "rm", "-q", "--ignore-unmatch", rel], cwd=ROOT, check=True)
        gone += 1
    print(f"  removed {gone} junk copies")

    t = ROOT / "tests" / "test_no_junk_copies.py"
    if t.exists():
        print("  guard test: already present (skip)")
        return
    t.write_text('''# ruff: noqa: ANN001, ANN201
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "planogram"


def test_no_bak_or_pre_copies_under_src():
    junk = [p.name for p in SRC.rglob("*")
            if p.is_file() and (".bak" in p.name or p.name.endswith(".pre"))]
    assert junk == [], f"stale copies under src/: {junk}"
''', encoding="utf-8", newline="\n")
    print("  guard test: OK")


if __name__ == "__main__":
    main()
