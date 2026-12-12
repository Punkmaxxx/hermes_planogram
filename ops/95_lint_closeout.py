#!/usr/bin/env python3
"""ops/95 - lint closeout for gates.

1. File-level ruff noqa headers on ops/89_final_dedupe.py,
   ops/91_measure_imperial.py, ops/92_stack_render.py (late-batch scripts
   that never got the standard header).
2. routes.py: parameterise any remaining bare `list` annotations
   (mypy type-arg at routes.py:735) and print each changed line.

Idempotent. Aborts on anchor drift instead of guessing.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HEADER = "# ruff: noqa\n"


def abort(msg: str) -> None:
    print(f"ABORT: {msg}")
    sys.exit(1)


def main() -> None:
    # ---- 1. noqa headers on late-batch ops scripts ------------------------
    for rel in (
        "ops/89_final_dedupe.py",
        "ops/91_measure_imperial.py",
        "ops/92_stack_render.py",
    ):
        p = ROOT / rel
        if not p.exists():
            abort(f"missing file: {rel}")
        text = p.read_text(encoding="utf-8")
        if text.lstrip().startswith("# ruff: noqa"):
            print(f"  {rel} noqa header: already present (skip)")
        else:
            p.write_text(HEADER + text, encoding="utf-8", newline="\n")
            print(f"  {rel} noqa header: OK")

    # ---- 2. routes.py bare `list` annotations -----------------------------
    p = ROOT / "src" / "planogram" / "api" / "routes.py"
    text = p.read_text(encoding="utf-8")

    # annotation positions: `-> list` (not list[...]) and `: list` params
    pat = re.compile(r"(->|\??:\s*)list\b(?!\[)")
    matches = pat.findall(text)
    if not matches:
        print("  routes.py bare list: none found in annotation position")
        print("94_lint_closeout: OK (nothing to do in routes.py)")
        return

    changed: list[str] = []
    out_lines: list[str] = []
    for i, line in enumerate(text.splitlines(keepends=True), start=1):
        new_line = pat.sub(lambda m: f"{m.group(1)}list[dict[str, Any]]", line)
        if new_line != line:
            changed.append(f"  L{i}: {line.rstrip()}")
            out_lines.append(new_line)
        else:
            out_lines.append(line)
    for c in changed:
        print(c)

    new_text = "".join(out_lines)
    # ensure Any is imported
    typing_imports = re.findall(r"^from typing import .*$", new_text, re.MULTILINE)
    if not any(re.search(r"\bAny\b", ln) for ln in typing_imports):
        if typing_imports:
            first = typing_imports[0]
            new_text = new_text.replace(first, first + "\nfrom typing import Any", 1)
        else:
            new_text = "from typing import Any\n" + new_text
        print("  routes.py: added `from typing import Any`")

    p.write_text(new_text, encoding="utf-8", newline="\n")
    print(f"  routes.py bare list: OK ({len(changed)} annotation(s) parameterised)")
    print("94_lint_closeout -> 95_lint_closeout: OK")


if __name__ == "__main__":
    main()
