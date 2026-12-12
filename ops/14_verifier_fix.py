# ruff: noqa
#!/usr/bin/env python3
"""14 v2: escape-proof patches. 09 gets a plain-string check + body print;
13 gets a hardened skip condition. Line-level regex, no escape guessing."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(rel: str) -> str:
    return (ROOT / rel).read_text()


def save(rel: str, text: str) -> None:
    (ROOT / rel).write_text(text)


print("== 09: replace the check line by prefix match (escape-proof) ==")
v = load("ops/09_verify_wip.py")
NEW09 = (
    '_i = units.find("def units_deep(")\n'
    '_j = units.find("\\n\\ndef ", _i)\n'
    "if _i != -1:\n"
    '    print("  [INFO] units_deep body:")\n'
    "    for _ln in units[_i:_j if _j != -1 else len(units)].splitlines():\n"
    '        print(f"  | {_ln}")\n'
    "_canon = 'if orientation == \"top_stack\":'\n"
    "_pos = units.find(_canon)\n"
    "_after = _pos != -1 and units[_pos:].split(\"\\n\", 1)[-1].strip()"
    ".startswith(\"return 1\")\n"
    "check(\"units_deep returns 1 for top_stack\", _after)\n"
)
pat = re.compile(r'^check\("units_deep returns 1 for top_stack".*$', re.M)
if "_canon = " in v:
    print("  skip (already applied): 09 verifier")
elif pat.search(v):
    save("ops/09_verify_wip.py", pat.sub(lambda m: NEW09, v))
    print("  applied: 09 verifier (plain-string check + body print)")
else:
    print("  WARN: 09 check line not found by prefix — paste ops/09_verify_wip.py")

print("== 13: skip only when units_deep is fully canonical ==")
t = load("ops/13_top_stack_final.py")
OLD_SKIP = (
    'if re.search(r"def units_deep\\([^)]*orientation", text):\n'
    '    print("  skip: units_deep already takes orientation")\n'
    "else:\n"
)
NEW_SKIP = (
    "CANON_DEEP = ('    if orientation == \"top_stack\":\\n        return 1\\n')\n"
    "if re.search(r\"def units_deep\\([^)]*orientation\", text)"
    " and CANON_DEEP in text:\n"
    '    print("  skip: units_deep already canonical")\n'
    "else:\n"
)
if NEW_SKIP in t:
    print("  skip (already applied): 13 skip-condition")
elif OLD_SKIP in t:
    save("ops/13_top_stack_final.py", t.replace(OLD_SKIP, NEW_SKIP, 1))
    print("  applied: 13 skip-condition hardened")
else:
    print("  WARN: 13 skip block not found — paste ops/13_top_stack_final.py")

print("14_verifier_fix: OK")
