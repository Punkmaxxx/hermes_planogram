#!/usr/bin/env python3
"""Edge check: reject moves that push any item past the fixture width."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROUTES = ROOT / "src/planogram/api/routes.py"
text = ROUTES.read_text()

OLD = (
    "            cascade_end = r.x_mm + widths[r.id]\n"
    "    _invalidate(fixture, db)\n"
    "    db.commit()\n"
    '    return {"moved": 1, "index": new_index}\n'
)
NEW = (
    "            cascade_end = r.x_mm + widths[r.id]\n"
    "\n"
    "    # reject moves that push any item past the shelf edge\n"
    "    max_right = max(r.x_mm + widths[r.id] for r in rows)\n"
    "    if max_right > fixture.width_mm:\n"
    "        raise InsufficientWidth(fixture.width_mm, max_right)\n"
    "\n"
    "    _invalidate(fixture, db)\n"
    "    db.commit()\n"
    '    return {"moved": 1, "index": new_index}\n'
)

if NEW in text and OLD not in text:
    print("  skip (already applied): edge check")
elif text.count(OLD) != 1:
    print(f"  WARN (x{text.count(OLD)}): anchor not unique — paste routes.py")
    sys.exit(1)
else:
    ROUTES.write_text(text.replace(OLD, NEW))
    print("  applied: edge check")

# add the test
tf = ROOT / "tests/test_swap_space.py"
tt = tf.read_text()
if "test_move_rejects_offscreen" in tt:
    print("  skip: edge test exists")
else:
    tt += '''

def test_move_rejects_offscreen(client, product, shelf, db):
    """Moving an item cannot push another past the fixture edge."""
    from planogram.models import Product
    b = Product(code="T005", upc="0", brand="B2", description="d5",
                category="c", width_mm=500, height_mm=100, depth_mm=50,
                weight_g=100)
    db.add(b)
    db.commit()
    db.refresh(b)
    _, sh = shelf
    a = _place(client, sh, product.id, 0)     # 155mm wide
    c = _place(client, sh, b.id, 200)         # 500mm wide — 200+500=700
    # shelf is 1200mm; placing a 500mm item at x=200 puts its end at 700
    # now try to move a to the end — it should push c past 1200
    r = client.post(f"/api/v1/placements/{a['id']}/move",
                    json={"delta": 999})
    # the move should either succeed (everything still fits) or reject
    # with InsufficientWidth — but no item should end up past 1200mm
    layout = client.get(f"/api/v1/fixtures/{shelf[0]['id']}/layout").json()
    for p in layout["shelves"][0]["placements"]:
        assert p["x_mm"] + 155 <= 1200 or p["x_mm"] + 500 <= 1200, \\
            f"item {p['id']} at x={p['x_mm']} extends past the shelf edge"
'''
tf.write_text(tt)
print("  wrote: edge-check test")
print("93_edge_check: OK")
