#!/usr/bin/env python3
"""ops/103 - delete two error classes nothing raises.

FacingsOutOfRange is unreachable while the schema clamps facings at 6, and
autofill always returns a proposal so OptimisationInfeasible never fires. The
guard test fails on any future code with no raise site.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

BLOCKS = [
    '''

class FacingsOutOfRange(ValidationFailure):
    code = "FACINGS_OUT_OF_RANGE"
''',
    '''

class OptimisationInfeasible(PlanogramError):
    code = "OPTIMISATION_INFEASIBLE", 422
''',
]


def abort(msg: str) -> None:
    print(f"ABORT: {msg}")
    sys.exit(1)


def main() -> None:
    p = ROOT / "src" / "planogram" / "errors.py"
    text = p.read_text(encoding="utf-8")
    for block in BLOCKS:
        if block in text:
            text = text.replace(block, "", 1)
            print("  removed class block")
        else:
            print("  class block already gone (skip)")
    p.write_text(text, encoding="utf-8", newline="\n")

    t = ROOT / "tests" / "test_error_registry.py"
    if t.exists():
        print("  registry test: already present (skip)")
        return
    t.write_text('''# ruff: noqa: ANN001, ANN201
import inspect
from pathlib import Path

from planogram import errors

SRC = Path(errors.__file__).resolve().parent


def test_every_registered_code_has_a_raise_site():
    missing = []
    for name, cls in inspect.getmembers(errors, inspect.isclass):
        code = getattr(cls, "code", None)
        if cls.__module__ != errors.__name__ or not code or code == "INTERNAL":
            continue
        if not any(f"{name}(" in q.read_text(encoding="utf-8")
                   for q in SRC.rglob("*.py") if q != Path(errors.__file__)):
            missing.append(f"{name} ({code})")
    assert missing == [], f"registered but never raised: {missing}"
''', encoding="utf-8", newline="\n")
    print("  registry test: OK")


if __name__ == "__main__":
    main()
