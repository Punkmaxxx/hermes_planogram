#!/usr/bin/env python3
"""ops/107 - sweep junk copies with unlink, not git rm.

`git rm --ignore-unmatch` exits 0 without touching disk when the path is
untracked, so 106 reported removing api/routes.py.bak while leaving it in
place. unlink works for both, and the following `git add -A` stages whatever
deletions git knows about.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROOTS = [ROOT / "src", ROOT / "tools"]


def main() -> None:
    doomed = [p for root in ROOTS if root.exists() for p in root.rglob("*")
              if p.is_file() and (".bak" in p.name or p.name.endswith(".pre"))]
    for p in doomed:
        p.unlink()
        print(f"  unlinked {p.relative_to(ROOT)}")
    print(f"  unlinked {len(doomed)} junk copies")

    q = ROOT / "ops" / "106_junk_sweep.py"
    text = q.read_text(encoding="utf-8")
    if "import sys\n" in text:
        q.write_text(text.replace("import sys\n", "", 1), encoding="utf-8", newline="\n")
        print("  ops/106: dropped unused `sys` import")
    else:
        print("  ops/106: no unused `sys` import (skip)")
    print("107_junk_unlink: OK")


if __name__ == "__main__":
    main()
