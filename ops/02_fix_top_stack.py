# ruff: noqa
#!/usr/bin/env python3
"""A1: thread orientation into units_deep; top_stack is one deep, not depth-many."""
from __future__ import annotations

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
        sys.exit(f"ABORT: {label}: anchor matched {n} times in {rel} (expected {expect}).")
    save(rel, text.replace(old, new))
    print(f"  applied: {label}")


swap("src/planogram/units.py",
     'def depth_used(orientation: Orientation, width_mm: int, depth_mm: int) -> int:\n'
     '    """Shelf depth consumed by one unit."""\n'
     '    return width_mm if orientation == "side" else depth_mm\n',
     'def depth_used(orientation: Orientation, width_mm: int, depth_mm: int) -> int:\n'
     '    """Shelf depth consumed by one unit."""\n'
     '    if orientation == "side":\n'
     '        return width_mm\n'
     '    if orientation == "top_stack":\n'
     '        return 0  # stacked above the shelf line: one deep by definition\n'
     '    return depth_mm\n',
     "A1 depth_used: top_stack consumes zero depth")

swap("src/planogram/units.py",
     "def units_deep(usable_depth_mm: int, depth_used_mm: int) -> int:\n"
     '    """Whole units front to back. Zero means the shelf is too shallow."""\n'
     "    if depth_used_mm <= 0:\n"
     "        return 0\n"
     "    return usable_depth_mm // depth_used_mm\n",
     'def units_deep(usable_depth_mm: int, depth_used_mm: int, orientation: str = "front") -> int:\n'
     '    """Whole units front to back. Zero means the shelf is too shallow."""\n'
     '    if orientation == "top_stack":\n'
     "        return 1\n"
     "    if depth_used_mm <= 0:\n"
     "        return 0\n"
     "    return usable_depth_mm // depth_used_mm\n",
     "A1 units_deep: orientation parameter, top_stack -> 1")

swap("src/planogram/api/routes.py",
     "    deep = units_deep(shelf.depth_mm, depth_used(p.orientation, prod.width_mm, prod.depth_mm))",
     "    deep = units_deep(shelf.depth_mm, depth_used(p.orientation, prod.width_mm, prod.depth_mm), p.orientation)",
     "A1 routes._placement_out passes orientation")

swap("src/planogram/api/routes.py",
     "    deep = units_deep(shelf.depth_mm, depth_used(body.orientation, prod.width_mm, prod.depth_mm))",
     "    deep = units_deep(shelf.depth_mm, depth_used(body.orientation, prod.width_mm, prod.depth_mm), body.orientation)",
     "A1 routes.place passes orientation")

swap("src/planogram/api/routes.py",
     "    new_deep = units_deep(shelf.depth_mm, depth_used(orientation, prod.width_mm, prod.depth_mm))",
     "    new_deep = units_deep(shelf.depth_mm, depth_used(orientation, prod.width_mm, prod.depth_mm), orientation)",
     "A1 routes.patch_placement passes orientation")

swap("src/planogram/export.py",
     "deep = units_deep(shelf.depth_mm, depth_used(p.orientation, prod.width_mm, prod.depth_mm))",
     "deep = units_deep(shelf.depth_mm, depth_used(p.orientation, prod.width_mm, prod.depth_mm), p.orientation)",
     "A1 export.py passes orientation", expect=2)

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
    "\n"
    "\n"
    "def test_extent_unchanged() -> None:\n"
    '    assert extent("front", 80, 40) == 80\n'
    '    assert extent("side", 80, 40) == 40\n'
    '    assert extent("top_stack", 80, 40) == 80\n'
)
print("  wrote: tests/test_top_stack_units.py")
print("02_fix_top_stack: OK")
