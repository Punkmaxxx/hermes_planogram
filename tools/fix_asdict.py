# ruff: noqa
#!/usr/bin/env python3
"""Replace __dict__ with dataclasses.asdict, restore autofill randomness."""
from __future__ import annotations

import py_compile
import shutil
import sys
from pathlib import Path

ROUTES = Path(__file__).resolve().parents[1] / "src" / "planogram" / "api" / "routes.py"
GO = "--go" in sys.argv


def sub(text, old, new, label):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"FAIL {label}: expected 1 match, found {n}")
    print(f"  ok   {label}")
    return text.replace(old, new)


src = ROUTES.read_text()

src = sub(
    src,
    "from collections.abc import Iterator\n",
    "from collections.abc import Iterator\nfrom dataclasses import asdict\n",
    "asdict import",
)
src = sub(
    src,
    '    return [f.__dict__ | {"placement_ids": list(f.placement_ids)} for f in found]',
    '    return [asdict(f) | {"placement_ids": list(f.placement_ids)} for f in found]',
    "shelf_findings asdict",
)
src = sub(
    src,
    '        blockers += [f.__dict__ | {"placement_ids": list(f.placement_ids)} for f in found if f.severity == "hard"]',
    '        blockers += [asdict(f) | {"placement_ids": list(f.placement_ids)} for f in found if f.severity == "hard"]',
    "approve asdict",
)
src = sub(
    src,
    '        "items": [i.__dict__ for i in proposal.items],\n'
    '        "rejected": [r.__dict__ for r in proposal.rejected],',
    '        "items": [asdict(i) for i in proposal.items],\n'
    '        "rejected": [asdict(r) for r in proposal.rejected],',
    "autofill payload asdict",
)
src = sub(
    src,
    "    category: str | None = None,\n    db: Session = Depends(db_dep),\n) -> ProposalOut:",
    "    category: str | None = None,\n    randomness: float = 0.6,\n"
    "    seed: int | None = None,\n    db: Session = Depends(db_dep),\n) -> ProposalOut:",
    "autofill randomness params",
)
src = sub(
    src,
    "        rules=rules(db),\n    )\n    payload = {",
    "        rules=rules(db),\n        randomness=randomness,\n        seed=seed,\n    )\n    payload = {",
    "autofill randomness passthrough",
)

if not GO:
    print("\ndry run — re-run with --go")
    raise SystemExit(0)

shutil.copy2(ROUTES, ROUTES.with_suffix(".py.bak"))
ROUTES.write_text(src)
py_compile.compile(str(ROUTES), doraise=True)
print("compiled clean")