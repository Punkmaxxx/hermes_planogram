# ruff: noqa
#!/usr/bin/env python3
"""Add the button-reorder endpoint the toolbar already calls."""
from __future__ import annotations

import py_compile
import shutil
import sys
from pathlib import Path

ROUTES = Path(__file__).resolve().parents[1] / "src" / "planogram" / "api" / "routes.py"
GO = "--go" in sys.argv

ROUTE = '''

class MoveIn(BaseModel):
    delta: int | None = None
    before_id: int | None = None


@router.post("/placements/{placement_id}/move")
def move_placement(
    placement_id: int, body: MoveIn | None = None, db: Session = Depends(db_dep)
) -> dict:
    p = db.get(Placement, placement_id)
    if p is None:
        raise NotFound(f"placement {placement_id} not found")
    shelf = shelf_or_404(db, p.shelf_id)
    fixture = fixture_or_404(db, shelf.fixture_id)
    body = body or MoveIn()

    rows = list(db.exec(select(Placement).where(Placement.shelf_id == shelf.id)
                        .order_by(Placement.x_mm)).all())
    index = next((i for i, r in enumerate(rows) if r.id == placement_id), None)
    if index is None:
        raise NotFound(f"placement {placement_id} not on shelf {shelf.id}")

    if body.before_id is not None:
        target = next((i for i, r in enumerate(rows) if r.id == body.before_id), None)
        if target is None:
            raise NotFound(f"placement {body.before_id} not on shelf {shelf.id}")
        new_index = target
    else:
        new_index = index + (body.delta or 0)
    new_index = max(0, min(len(rows) - 1, new_index))
    if new_index == index:
        return {"moved": 0}

    widths = {}
    for r in rows:
        prod = product_or_404(db, r.product_id)
        widths[r.id] = extent(r.orientation, prod.width_mm, prod.depth_mm) * r.facings  # type: ignore[arg-type]
    if sum(widths.values()) > fixture.width_mm:
        raise InsufficientWidth(fixture.width_mm, sum(widths.values()))

    rows.pop(index)
    rows.insert(new_index, p)

    cursor = 0
    for r in rows:
        r.x_mm = cursor
        cursor += widths[r.id]
        db.add(r)
    db.commit()
    return {"moved": 1, "index": new_index}
'''

src = ROUTES.read_text()

if "/move\"" in src:
    raise SystemExit("move route already present")

old_import = "from sqlmodel import Session, select"
if src.count(old_import) != 1:
    raise SystemExit("FAIL: sqlmodel import not found exactly once")
src = src.replace(old_import, "from pydantic import BaseModel\n" + old_import, 1)
print("  ok   BaseModel import")

if "class MoveIn" in src:
    raise SystemExit("MoveIn already defined")

src = src.rstrip("\n") + "\n" + ROUTE
print("  ok   move endpoint appended")

if not GO:
    print("\ndry run — re-run with --go")
    raise SystemExit(0)

shutil.copy2(ROUTES, ROUTES.with_suffix(".py.bak"))
ROUTES.write_text(src)
py_compile.compile(str(ROUTES), doraise=True)
print("compiled clean")