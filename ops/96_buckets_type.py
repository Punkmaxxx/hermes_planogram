#!/usr/bin/env python3
"""ops/96 - parameterise the bare nested `list` in the auto-space
buckets variable annotation (mypy type-arg at routes.py:735).

Idempotent. Aborts on anchor drift.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

OLD = "    buckets: dict[int, list] = {k: [] for k in range(len(intervals))}"
NEW = "    buckets: dict[int, list[Any]] = {k: [] for k in range(len(intervals))}"


def abort(msg: str) -> None:
    print(f"ABORT: {msg}")
    sys.exit(1)


def main() -> None:
    p = ROOT / "src" / "planogram" / "api" / "routes.py"
    if not p.exists():
        abort("missing file: src/planogram/api/routes.py")
    text = p.read_text(encoding="utf-8")

    if NEW in text:
        print("  buckets annotation: already parameterised (skip)")
        return

    if text.count(OLD) != 1:
        abort(f"expected exactly 1 buckets line, found {text.count(OLD)}")

    text = text.replace(OLD, NEW, 1)

    # Any must be imported
    import re
    typing_imports = re.findall(r"^from typing import .*$", text, re.MULTILINE)
    if not any(re.search(r"\bAny\b", ln) for ln in typing_imports):
        if typing_imports:
            first = typing_imports[0]
            text = text.replace(first, first + "\nfrom typing import Any", 1)
        else:
            text = "from typing import Any\n" + text
        print("  routes.py: added `from typing import Any`")

    p.write_text(text, encoding="utf-8", newline="\n")
    print("  buckets annotation: OK (dict[int, list] -> dict[int, list[Any]])")
    print("96_buckets_type: OK")


if __name__ == "__main__":
    main()
