#!/usr/bin/env python3
"""ops/105 - close the two gate failures from batch C.

1. Delete the five junk copies 101 missed under src/planogram/api/ (101 walked
   only src/planogram, not its subdirectories).
2. Remove OptimisationInfeasible by class name rather than by exact block -
   its `code = "X", 422` line assigns a tuple and the blank-line count in the
   anchor did not match, so 103 skipped it while its own test caught it.
3. Drop the now-unused `sys` import from ops/101.
4. Sort the schemas import block (FindingOut before FixtureIn) for ruff I001.

Idempotent. Aborts on anchor drift.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

JUNK = [
    "src/planogram/api/routes.py.bak",
    "src/planogram/api/routes.py.bak1796261488",
    "src/planogram/api/routes.py.bak1796262309",
    "src/planogram/api/routes.py.bak1796262815",
    "src/planogram/api/errors.py.pre",
]

IMPORT_OLD = "    ApplyIn,\n    FixtureIn,\n    FixtureOut,\n    FindingOut,\n    LayoutOut,"
IMPORT_NEW = "    ApplyIn,\n    FindingOut,\n    FixtureIn,\n    FixtureOut,\n    LayoutOut,"


def abort(msg: str) -> None:
    print(f"ABORT: {msg}")
    sys.exit(1)


def drop_class(path: Path, name: str) -> None:
    text = path.read_text(encoding="utf-8")
    marker = f"class {name}("
    i = text.find(marker)
    if i == -1:
        print(f"  {name}: already gone (skip)")
        return
    start = i
    while start > 0 and text[start - 1] == "\n":
        start -= 1
    j = text.find("\nclass ", i)
    if j == -1:
        abort(f"{name}: no following class definition to bound the block")
    path.write_text(text[:start] + "\n\n\n" + text[j + 1:], encoding="utf-8", newline="\n")
    print(f"  {name}: removed")


def main() -> None:
    gone = 0
    for rel in JUNK:
        if (ROOT / rel).exists():
            subprocess.run(["git", "rm", "-q", "--ignore-unmatch", rel], cwd=ROOT, check=True)
            gone += 1
    print(f"  removed {gone} junk copies under src/planogram/api")

    drop_class(ROOT / "src" / "planogram" / "errors.py", "OptimisationInfeasible")

    p = ROOT / "ops" / "101_drop_junk_copies.py"
    text = p.read_text(encoding="utf-8")
    if "import sys\n" in text:
        p.write_text(text.replace("import sys\n", "", 1), encoding="utf-8", newline="\n")
        print("  ops/101: dropped unused `sys` import")
    else:
        print("  ops/101: no unused `sys` import (skip)")

    p = ROOT / "src" / "planogram" / "api" / "routes.py"
    text = p.read_text(encoding="utf-8")
    if IMPORT_NEW in text:
        print("  routes.py imports: already sorted (skip)")
    else:
        if text.count(IMPORT_OLD) != 1:
            abort(f"expected 1 schemas import block, found {text.count(IMPORT_OLD)}")
        p.write_text(text.replace(IMPORT_OLD, IMPORT_NEW, 1), encoding="utf-8", newline="\n")
        print("  routes.py imports: OK (FindingOut before FixtureIn)")

    print("105_batch_c_close: OK")


if __name__ == "__main__":
    main()
