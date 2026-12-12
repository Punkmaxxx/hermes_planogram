# ruff: noqa
#!/usr/bin/env python3
"""15: scope the top_stack check to the units_deep slice, not the whole file."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

p = ROOT / "ops/09_verify_wip.py"
v = p.read_text()

NEW_BLOCK = (
    "_body = units[_i:_j if _j != -1 else len(units)] if _i != -1 else \"\"\n"
    "_canon = 'if orientation == \"top_stack\":'\n"
    "_pos = _body.find(_canon)\n"
    "_after = _pos != -1 and _body[_pos:].split(\"\\n\", 1)[-1].strip()"
    ".startswith(\"return 1\")\n"
    "check(\"units_deep returns 1 for top_stack\", _after)\n"
)

pat = re.compile(
    r"^_canon = .*?^check\(\"units_deep returns 1 for top_stack\", _after\)\n",
    re.M | re.S,
)
if "_body = units[_i:_j" in v:
    print("  skip (already applied): 09 slice-scoped check")
elif pat.search(v):
    p.write_text(pat.sub(lambda m: NEW_BLOCK, v))
    print("  applied: 09 slice-scoped units_deep check")
else:
    print("  WARN: previous check block not found — paste ops/09_verify_wip.py")

print("15_verifier_fix2: OK")
