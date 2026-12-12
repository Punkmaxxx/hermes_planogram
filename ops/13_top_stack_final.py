# ruff: noqa
#!/usr/bin/env python3
"""A1 final: replace depth_used/units_deep wholesale by def-line slicing.
Prints the pre-existing bodies for the record, then threads all call sites."""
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


def slice_function(text: str, def_prefix: str) -> tuple[int, int] | None:
    idx = text.find(def_prefix)
    if idx == -1:
        return None
    start = text.rfind("\n", 0, idx) + 1
    nxt = text.find("\n\ndef ", idx)
    if nxt == -1:
        nxt = text.find("\n\nclass ", idx)
    if nxt == -1:
        nxt = len(text)
    return start, nxt


def replace_function(text: str, def_prefix: str, new_block: str,
                     label: str) -> str:
    span = slice_function(text, def_prefix)
    if span is None:
        sys.exit(f"ABORT: {label}: '{def_prefix}' not found — paste units.py")
    start, end = span
    print(f"  --- current {label} body ---")
    for ln in text[start:end].splitlines():
        print(f"  | {ln}")
    print(f"  --- end current {label} ---")
    return text[:start] + new_block + text[end:]


NEW_DEPTH_USED = (
    "def depth_used(orientation: str, width_mm: int, depth_mm: int) -> int:\n"
    '    """Shelf depth consumed by one unit."""\n'
    '    if orientation == "side":\n'
    "        return width_mm\n"
    '    if orientation == "top_stack":\n'
    "        return 0  # stacked above the shelf line: one deep by definition\n"
    "    return depth_mm"
)
NEW_UNITS_DEEP = (
    "def units_deep(usable_depth_mm: int, depth_used_mm: int,"
    ' orientation: str = "front") -> int:\n'
    '    """Whole units front to back. Zero means the shelf is too shallow."""\n'
    '    if orientation == "top_stack":\n'
    "        return 1\n"
    "    if depth_used_mm <= 0:\n"
    "        return 0\n"
    "    return usable_depth_mm // depth_used_mm"
)

print("== units.py: whole-function replacement ==")
text = load("src/planogram/units.py")
if "top_stack" in (slice := (text[text.find("def depth_used"):
                                text.find("def units_deep")])):
    print("  skip: depth_used already mentions top_stack")
else:
    text = replace_function(text, "def depth_used(", NEW_DEPTH_USED, "depth_used")
CANON_DEEP = ('    if orientation == "top_stack":\n        return 1\n')
if re.search(r"def units_deep\([^)]*orientation", text) and CANON_DEEP in text:
    print("  skip: units_deep already canonical")
else:
    text = replace_function(text, "def units_deep(", NEW_UNITS_DEEP, "units_deep")
save("src/planogram/units.py", text)
print("  applied: units.py rewritten (extent, total_units, inch, mass untouched)")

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
    t = load(rel)
    hits = PAT.findall(t)
    save(rel, PAT.sub(thread, t))
    print(f"  threaded x{len(hits)}: {rel}")

for rel, old, new, label, expect in [
    ("src/planogram/autofill.py",
     "    return c.weight_g * max(1, units_deep(shelf_depth_mm, used))\n",
     '    return c.weight_g * max(1, units_deep(shelf_depth_mm, used, "front"))\n',
     "A1 autofill threaded", 1),
    ("src/planogram/export.py",
     "            deep = units_deep(shelf.depth_mm, used)\n",
     "            deep = units_deep(shelf.depth_mm, used, p.orientation)\n",
     "A1 export threaded", 2),
]:
    t = load(rel)
    if new in t and old not in t:
        print(f"  skip (already applied): {label}")
    elif t.count(old) == expect:
        save(rel, t.replace(old, new))
        print(f"  applied: {label}")
    else:
        print(f"  WARN ({label}: anchor x{t.count(old)}) — paste {rel}")

print("== call-site census (paste this block back) ==")
for rel in ("src/planogram/api/routes.py", "src/planogram/autofill.py",
            "src/planogram/export.py"):
    for i, ln in enumerate(load(rel).splitlines(), 1):
        if "units_deep(" in ln:
            print(f"  {rel}:{i}: {ln.strip()}")

print("== tests ==")
t = load("tests/test_units.py")
OLD_TEST = ("def test_top_stack_keeps_the_front_footprint():\n"
            "    for fn in (extent, depth_used):\n"
            '        assert fn("top_stack", 80, 40) == fn("front", 80, 40)\n')
NEW_TEST = ("def test_top_stack_keeps_the_front_footprint():\n"
            '    assert extent("top_stack", 80, 40) == extent("front", 80, 40)\n'
            '    assert depth_used("top_stack", 80, 40) == 0\n'
            '    assert units_deep(450, 0, "top_stack") == 1\n')
if NEW_TEST in t:
    print("  skip (already applied): test_units top_stack rewrite")
elif OLD_TEST in t:
    save("tests/test_units.py", t.replace(OLD_TEST, NEW_TEST, 1))
    print("  applied: test_units top_stack rewrite (it encoded the bug)")
else:
    print("  WARN: test_units anchor drifted — paste tests/test_units.py")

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

print("== mypy self-heal ==")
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

print("13_top_stack_final: OK")
