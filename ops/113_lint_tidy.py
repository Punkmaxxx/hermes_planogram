#!/usr/bin/env python3
"""ops/113 - clear the four ruff findings from batch D.

Two unused `sys` imports in ops/110 and ops/111, and ANN202 on the private
helpers in the two new tests (their noqa headers cover ANN001/ANN201, not
ANN202). Annotate rather than widen the headers.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PAIRS = [
    ("ops/110_unescape_entities.py", "import sys\n", ""),
    ("ops/111_frozen_jar16.py", "import sys\n", ""),
    ("tests/test_catalogue_formats.py",
     "def _row(code):", "def _row(code: str) -> dict[str, str]:"),
    ("tests/test_upc_audit.py", "def _mod():", "def _mod() -> types.ModuleType:"),
    ("tests/test_upc_audit.py",
     "import importlib.util\nfrom pathlib import Path",
     "import importlib.util\nimport types\nfrom pathlib import Path"),
]


def abort(msg: str) -> None:
    print(f"ABORT: {msg}")
    sys.exit(1)


def main() -> None:
    for rel, old, new in PAIRS:
        p = ROOT / rel
        text = p.read_text(encoding="utf-8")
        if new and new in text:
            print(f"  {rel}: already applied (skip)")
            continue
        if text.count(old) != 1:
            abort(f"{rel}: expected 1 {old!r}, found {text.count(old)}")
        p.write_text(text.replace(old, new, 1), encoding="utf-8", newline="\n")
        print(f"  {rel}: {old.strip()!r} -> {new.strip()!r}")
    print("113_lint_tidy: OK")


if __name__ == "__main__":
    main()
