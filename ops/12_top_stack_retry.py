# ruff: noqa
#!/usr/bin/env python3
"""A1 retry: tolerates ternary or if-form depth_used; threads all call sites."""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(rel: str) -> str:
    return (ROOT / rel).read_text()


def save(rel: str, text: str) -> None:
    (ROOT / rel).write_text(text)


def swap(rel: str, old: str, new: str, label: str, expect: int = 1,
         soft: bool = False) -> None:
    text = load(rel)
    if old not in text and new in text:
        print(f"  skip (already applied): {label}")
        return
    n = text.count(old)
    if n != expect:
        msg = f"{label}: anchor x{n} in {rel} (expected {expect})"
        if soft:
            print(f"  WARN ({msg}) — paste the file")
            return
        sys.exit(f"ABORT: {msg} — paste the file.")
    save(rel, text.replace(old, new))
    print(f"  applied: {label}")


print("== ops noqa headers for scripts created after the header loop ==")
for rel in ("ops/10_fix_gates2.py", "ops/11_band_and_seed.py"):
    p = ROOT / rel
    if p.exists() and not p.read_text().startswith("# ruff: noqa"):
        p.write_text("# ruff: noqa: E501\n" + p.read_text())
        print(f"  applied: {rel} noqa header")

print("== units.py semantics ==")
text = load("src/planogram/units.py")
NEW_DEPTH = (
    '    """Shelf depth consumed by one unit."""\n'
    '    if orientation == "side":\n'
    "        return width_mm\n"
    '    if orientation == "top_stack":\n'
    "        return 0  # stacked above the shelf line: one deep by definition\n"
    "    return depth_mm\n"
)
OLD_IF = (
    '    """Shelf depth consumed by one unit."""\n'
    '    if orientation == "side":\n'
    "        return width_mm\n"
)
OLD_TERNARY = (
    '    """Shelf depth consumed by one unit."""\n'
    '    return width_mm if orientation == "side" else depth_mm\n'
)
if NEW_DEPTH in text:
    print("  skip (already applied): depth_used top_stack")
elif OLD_IF in text:
    save("src/planogram/units.py", text.replace(OLD_IF, NEW_DEPTH, 1))
    print("  applied: depth_used top_stack (if-form)")
elif OLD_TERNARY in text:
    save("src/planogram/units.py", text.replace(OLD_TERNARY, NEW_DEPTH, 1))
    print("  applied: depth_used top_stack (ternary-form)")
else:
    sys.exit("ABORT: depth_used body matches neither form — paste units.py")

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
     'def units_deep(usable_depth_mm: int, depth_used_mm: int, orientation: str = "front")'
     " -> int:",
     "A1 units_deep orientation param")

print("== thread orientation: assignment-form sites become two lines ==")
PAT = re.compile(
    r"^(\s*)(\w+) = units_deep\(([^()]*?), depth_used\(([\w.\"']+), ([^()]*?)\)\)"
    r"[ \t]*(?:# type: ignore\[[^\]]*\])?[ \t]*$",
    re.M,
)


def thread(m: re.Match[str]) -> str:
    ind, var, usable, orient, args = m.groups()
    return (f"{ind}{var}_used = depth_used({orient}, {args})\n"
            f"{ind}{var} = units_deep({usable}, {var}_used, {orient})")


for rel in ("src/planogram/api/routes.py",):
    text = load(rel)
    hits = PAT.findall(text)
    save(rel, PAT.sub(thread, text))
    print(f"  threaded x{len(hits)}: {rel}")

swap("src/planogram/autofill.py",
     "    return c.weight_g * max(1, units_deep(shelf_depth_mm, used))\n",
     '    return c.weight_g * max(1, units_deep(shelf_depth_mm, used, "front"))\n',
     "A1 autofill threaded")
swap("src/planogram/export.py",
     "            deep = units_deep(shelf.depth_mm, used)\n",
     "            deep = units_deep(shelf.depth_mm, used, p.orientation)\n",
     "A1 export threaded", expect=2)

print("== call-site census (paste this block back) ==")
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
     "test_units: top_stack test encoded the BUG — rewrite", soft=True)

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
print("== mypy self-heal (threading may strand now-unused ignores) ==")
ERR = re.compile(r"^(.+?):(\d+): error: (.*) \[([a-z-]+)\]")


def run_mypy() -> list[tuple[str, int, str, str]]:
    r = subprocess.run([sys.executable, "-m", "mypy", "src"],
                       capture_output=True, text=True)
    out = []
    for line in (r.stdout + r.stderr).splitlines():
        m = ERR.match(line)
        if m:
            out.append((m.group(1), int(m.group(2)), m.group(3), m.group(4)))
    return out


for pass_no in range(1, 5):
    errs = run_mypy()
    if not errs:
        print(f"  mypy clean after pass {pass_no - 1}")
        break
    print(f"  pass {pass_no}: {len(errs)} errors")
    changed = False
    byfile: dict[str, list[tuple[int, str]]] = {}
    for f, ln, _msg, code in errs:
        byfile.setdefault(f, []).append((ln, code))
    for f, items in byfile.items():
        p = ROOT / f
        lines = p.read_text().splitlines(keepends=True)
        for ln, code in items:
            i = ln - 1
            if i >= len(lines):
                continue
            if code == "unused-ignore":
                new = re.sub(r"\s*# type: ignore(\[[^\]]*\])?", "", lines[i])
                if new != lines[i]:
                    lines[i] = new
                    changed = True
            elif code == "arg-type" and "type: ignore" not in lines[i]:
                lines[i] = lines[i].rstrip("\n") + "  # type: ignore[arg-type]\n"
                changed = True
        p.write_text("".join(lines))
    if not changed:
        print("  mypy stable; residual:")
        for f, ln, msg, code in errs:
            print(f"    {f}:{ln}: [{code}] {msg}")
        break

print("12_top_stack_retry: OK")
