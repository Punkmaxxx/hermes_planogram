#!/usr/bin/env python3
"""ops/102 - remove config.default_load_g.

Dead: nothing reads it, and it contradicts Shelf.load_g / ShelfIn.load_g.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LINE = "    default_load_g: int = 150_000\n"


def abort(msg: str) -> None:
    print(f"ABORT: {msg}")
    sys.exit(1)


def main() -> None:
    p = ROOT / "src" / "planogram" / "config.py"
    text = p.read_text(encoding="utf-8")
    if LINE not in text:
        print("  default_load_g: already gone (skip)")
    else:
        if text.count(LINE) != 1:
            abort("default_load_g line not unique")
        p.write_text(text.replace(LINE, "", 1), encoding="utf-8", newline="\n")
        print("  default_load_g: removed")

    t = ROOT / "tests" / "test_config.py"
    if t.exists():
        print("  config test: already present (skip)")
        return
    t.write_text('''# ruff: noqa: ANN001, ANN201
from planogram.config import Settings


def test_no_dead_load_default():
    assert "default_load_g" not in Settings.model_fields
''', encoding="utf-8", newline="\n")
    print("  config test: OK")


if __name__ == "__main__":
    main()
