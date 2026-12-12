#!/usr/bin/env python3
"""ops/98 - align ShelfIn.depth_mm with models.Shelf.depth_mm (600).

450 was left from the reverted shelf-depth decision; the model, migration and
every live shelf are 600. A client omitting depth got a shelf 150mm shallower
than the UI ever creates. The test asserting 450 moves with it.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

OLD = "    depth_mm: int = Field(default=450, ge=80, le=900)"
NEW = "    depth_mm: int = Field(default=600, ge=80, le=900)"


def abort(msg: str) -> None:
    print(f"ABORT: {msg}")
    sys.exit(1)


def main() -> None:
    p = ROOT / "src" / "planogram" / "schemas.py"
    text = p.read_text(encoding="utf-8")
    if NEW in text:
        print("  ShelfIn default: already 600 (skip)")
    else:
        if text.count(OLD) != 1:
            abort(f"expected 1 ShelfIn depth line, found {text.count(OLD)}")
        p.write_text(text.replace(OLD, NEW, 1), encoding="utf-8", newline="\n")
        print("  ShelfIn default: OK (450 -> 600)")

    t = ROOT / "tests" / "test_api.py"
    tt = t.read_text(encoding="utf-8")
    if "test_shelf_depth_defaults_to_600" in tt:
        print("  depth test: already renamed (skip)")
        return
    if tt.count("test_shelf_depth_defaults_to_450") != 1:
        abort("test_shelf_depth_defaults_to_450 not found exactly once")
    tt = tt.replace("test_shelf_depth_defaults_to_450", "test_shelf_depth_defaults_to_600", 1)
    tt = tt.replace('assert sh["depth_mm"] == 450', 'assert sh["depth_mm"] == 600', 1)
    t.write_text(tt, encoding="utf-8", newline="\n")
    print("  depth test: OK (renamed, asserts 600)")


if __name__ == "__main__":
    main()
