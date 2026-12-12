# ruff: noqa
#!/usr/bin/env python3
"""A1: units.py semantics + thread orientation into every units_deep call site."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(rel: str) -> str:
    return (ROOT / rel).read_text()


def save(rel: str, text: str) -> None:
    (ROOT / rel).write_text(text)


def swap(rel: str, old: str, new: str, label: str, expect: int = 1) -> None:
    text = load(rel)
    if old not in text and new in text:
        print(f"  skip (already applied): {label}")
        return
    n = text.count(old)
    if n != expect:
        sys.exit(f"ABORT: {label}: anchor x{n} in {rel} (expected {expect}) — paste the file.")
    save(rel, text.replace(old, new))
    print(f"  applied: {label}")


print("== units.py semantics ==")
swap("src/planogram/units.py",
     '    """Shelf depth consumed by one unit."""\n'
     '    if orientation == "side":\n'
     '        return width_mm\n',
     '    """Shelf depth consumed by one unit."""\n'
     '    if orientation == "side":\n'
     '        return width_mm\n'
     '    if orientation == "top_stack":\n'
     '        return 0  # stacked above the shelf line: one deep by definition\n',
     "A1 depth_used: top_stack consumes zero depth")
swap("src/planogram/units.py",
     '    """Whole units front to back. Zero means the shelf is too shallow."""\n'
     "    if depth_used_mm <= 0:\n"
     "        return 0\n",
     '    """Whole units front to back. Zero means the shelf is too shallow."""\n'
     '    if orientation == "top_stack":\n'
     "        return 1\n"
     "    if depth_used_mm <= 0:\n"
     "        return 0\n",
     "A1 units_deep: top_stack -> 1")
swap("src/planogram/units.py",
     "def units_deep(usable_depth_mm: int, depth_used_mm: int) -> int:",
     'def units_deep(usable_depth_mm: int, depth_used_mm: int, orientation: str = "front") -> int:',
     "A1 units_deep orientation param")

print("== thread orientation through call sites (regex, drift-tolerant) ==")
PAT = re.compile(r"units_deep\(([^()]*?), depth_used\(([\w.\"']+), ([^()]*?)\)\)")
for rel in ("src/planogram/api/routes.py", "src/planogram/autofill.py"):
    text = load(rel)
    hits = PAT.findall(text)
    text = PAT.sub(r"units_deep(\1, depth_used(\2, \3), \2)", text)
    save(rel, text)
    print(f"  threaded x{len(hits)}: {rel}")

print("== export (lines already wrapped by repair batch — exact form) ==")
swap("src/planogram/export.py",
     "            deep = units_deep(shelf.depth_mm, used)\n",
     "            deep = units_deep(shelf.depth_mm, used, p.orientation)\n",
     "A1 export threaded", expect=2)

print("== call-site census (paste this block back if any line looks off) ==")
for rel in ("src/planogram/api/routes.py", "src/planogram/autofill.py",
            "src/planogram/export.py"):
    for i, ln in enumerate(load(rel).splitlines(), 1):
        if "units_deep(" in ln:
            print(f"  {rel}:{i}: {ln.strip()}")

print("== tests ==")
swap("tests/test_units.py",
     "def test_top_stack_keeps_the_front_footprint():\n"
     "    for fn in (extent, depth_used):\n"
     '        assert fn("top_stack", 80, 40) == fn("front", 80, 40)\n',
     "def test_top_stack_keeps_the_front_footprint():\n"
     '    assert extent("top_stack", 80, 40) == extent("front", 80, 40)\n'
     '    assert depth_used("top_stack", 80, 40) == 0\n'
     '    assert units_deep(450, 0, "top_stack") == 1\n',
     "test_units: top_stack encodes the BUG — rewrite")

(ROOT / "tests/test_top_stack_units.py").write_text(
    '"""A1: top_stack is one deep; front/side arithmetic unchanged."""\n'
    "from planogram.units import depth_used, extent, total_units, units_deep\n"
    "\n"
    "\n"
    "def test_top_stack_depth_used_is_zero() -> None:\n"
    '    assert depth_used("top_stack", 80, 40) == 0\n'
    "\n"
    "\n"
    "def test_top_stack_is_one_deep() -> None:\n"
    '    assert units_deep(450, 0, "top_stack") == 1\n'
    '    assert units_deep(80, 0, "top_stack") == 1\n'
    "\n"
    "\n"
    "def test_top_stack_total_units_no_double_count() -> None:\n"
    "    assert total_units(3, 1, 2) == 6\n"
    "\n"
    "\n"
    "def test_front_and_side_unchanged() -> None:\n"
    '    assert depth_used("front", 80, 40) == 40\n'
    '    assert depth_used("side", 80, 40) == 80\n'
    '    assert units_deep(450, 40) == 11\n'
    '    assert units_deep(450, 40, "front") == 11\n'
    '    assert units_deep(80, 40, "front") == 2\n'
    '    assert units_deep(40, 40, "front") == 1\n'
    '    assert units_deep(39, 40, "front") == 0\n'
)
print("02b_top_stack: OK")
