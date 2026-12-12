#!/usr/bin/env python3
"""ops/97 - scope the move edge check to the moved run.

93 checked max(x + width) across the whole shelf, so a row already sitting
past the edge made every later move on that shelf fail. cascade_end is the
right edge of the run the move actually touched; it still rejects overflow.

Idempotent. Aborts on anchor drift.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

OLD = """    # reject moves that push any item past the shelf edge
    max_right = max(r.x_mm + widths[r.id] for r in rows)
    if max_right > fixture.width_mm:
        raise InsufficientWidth(fixture.width_mm, max_right)
"""
NEW = """    # reject moves whose cascade pushes the run past the shelf edge; rows
    # that were already off-edge elsewhere do not block unrelated moves
    if cascade_end > fixture.width_mm:
        raise InsufficientWidth(fixture.width_mm, cascade_end)
"""


def abort(msg: str) -> None:
    print(f"ABORT: {msg}")
    sys.exit(1)


def main() -> None:
    p = ROOT / "src" / "planogram" / "api" / "routes.py"
    if not p.exists():
        abort("missing file: src/planogram/api/routes.py")
    text = p.read_text(encoding="utf-8")
    if NEW in text:
        print("  move edge scope: already applied (skip)")
    else:
        if text.count(OLD) != 1:
            abort(f"expected 1 edge-check block, found {text.count(OLD)}")
        text = text.replace(OLD, NEW, 1)
        p.write_text(text, encoding="utf-8", newline="\n")
        print("  move edge scope: OK (whole-shelf max -> cascade_end)")

    t = ROOT / "tests" / "test_swap_space.py"
    if not t.exists():
        abort("missing file: tests/test_swap_space.py")
    tt = t.read_text(encoding="utf-8")
    if "test_move_allowed_when_another_row_is_already_off_edge" in tt:
        print("  move edge tests: already present (skip)")
        return
    tt += '''

def test_move_allowed_when_another_row_is_already_off_edge(client, product, shelf, db):
    """A row parked past the edge must not block moves that never touch it."""
    from planogram.models import Placement
    _, sh = shelf
    a = _place(client, sh, product.id, 0)
    _place(client, sh, product.id, 155)
    c = _place(client, sh, product.id, 310)
    row = db.get(Placement, c["id"])
    row.x_mm = 1300
    db.add(row)
    db.commit()
    r = client.post(f"/api/v1/placements/{a['id']}/move", json={"delta": 1})
    assert r.status_code == 200, r.text


def test_move_that_pushes_the_run_past_the_edge_is_rejected(client, product):
    fx = client.post("/api/v1/fixtures",
                     json={"name": "N", "width_mm": 500, "height_mm": 1800}).json()
    sh = client.post(f"/api/v1/fixtures/{fx['id']}/shelves",
                     json={"elevation_mm": 400, "depth_mm": 400}).json()
    a = _place(client, sh, product.id, 0)
    _place(client, sh, product.id, 155)
    _place(client, sh, product.id, 310)
    r = client.post(f"/api/v1/placements/{a['id']}/move", json={"delta": 999})
    assert r.status_code == 422
    assert r.json()["code"] == "INSUFFICIENT_WIDTH"
'''
    t.write_text(tt, encoding="utf-8", newline="\n")
    print("  move edge tests: OK (2 added)")


if __name__ == "__main__":
    main()
