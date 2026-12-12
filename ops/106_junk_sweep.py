#!/usr/bin/env python3
"""ops/106 - delete every *.bak / *.pre copy under src/ and tools/.

101 and 105 both worked from hand-written lists and each missed files. This
walks the tree with the same predicate the guard test uses, so the set is
whatever is actually there. The test is widened to cover tools/ too.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROOTS = [ROOT / "src", ROOT / "tools"]

TEST = '''# ruff: noqa: ANN001, ANN201
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _junk(root: Path) -> list[str]:
    return sorted(str(p.relative_to(ROOT)) for p in root.rglob("*")
                  if p.is_file() and (".bak" in p.name or p.name.endswith(".pre")))


def test_no_bak_or_pre_copies():
    for root in ("src", "tools"):
        assert _junk(ROOT / root) == [], f"stale copies under {root}/: {_junk(ROOT / root)}"
'''


def main() -> None:
    doomed: list[Path] = []
    for root in ROOTS:
        if not root.exists():
            continue
        doomed += [p for p in root.rglob("*")
                   if p.is_file() and (".bak" in p.name or p.name.endswith(".pre"))]
    if not doomed:
        print("  no junk copies left (skip)")
    for p in doomed:
        rel = str(p.relative_to(ROOT))
        subprocess.run(["git", "rm", "-q", "--ignore-unmatch", rel], cwd=ROOT, check=True)
        print(f"  removed {rel}")
    print(f"  removed {len(doomed)} junk copies")

    t = ROOT / "tests" / "test_no_junk_copies.py"
    if t.read_text(encoding="utf-8") == TEST:
        print("  guard test: already widened (skip)")
    else:
        t.write_text(TEST, encoding="utf-8", newline="\n")
        print("  guard test: widened to src/ and tools/")
    print("106_junk_sweep: OK")


if __name__ == "__main__":
    main()
