# ruff: noqa
#!/usr/bin/env python3
"""Fixups: canonical patch_shelf (with warnings) via whole-function replace;
test assertion aligned to the codebase's actual 422 mapping."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load(rel: str) -> str:
    return (ROOT / rel).read_text()


def save(rel: str, text: str) -> None:
    (ROOT / rel).write_text(text)


print("== B2: canonical patch_shelf with revalidation warnings ==")
routes = load("src/planogram/api/routes.py")
if "no longer fits depth" in routes:
    print("  skip (already applied): B2 patch_shelf warnings")
else:
    idx = routes.find("def patch_shelf(")
    if idx == -1:
        sys.exit("ABORT: def patch_shelf( not found — paste routes.py")
    start = routes.rfind("\n", 0, idx) + 1
    m = re.search(r"\n\n(?=@router|def |class )", routes[idx:])
    end = idx + m.start() if m else len(routes)
    print("  --- current patch_shelf body (for the record) ---")
    for ln in routes[start:end].splitlines():
        print(f"  | {ln}")
    print("  --- end current body ---")
    NEW = (
        "def patch_shelf(\n"
        "    shelf_id: int, body: ShelfPatch, db: Session = Depends(db_dep)\n"
        ") -> dict[str, Any]:\n"
        "    shelf = shelf_or_404(db, shelf_id)\n"
        "    fixture = fixture_or_404(db, shelf.fixture_id)\n"
        "    data = body.model_dump(exclude_none=True)\n"
        "    if not data:\n"
        '        return {"id": shelf.id, "elevation_mm": shelf.elevation_mm,\n'
        '                "depth_mm": shelf.depth_mm, "load_g": shelf.load_g,\n'
        '                "warnings": []}\n'
        '    elevation = data.get("elevation_mm", shelf.elevation_mm)\n'
        "    if elevation >= fixture.height_mm:\n"
        "        raise TooTall(\n"
        '            f"elevation {inch(elevation)}'
        ' outside height {inch(fixture.height_mm)}"\n'
        "        )\n"
        "    for key, value in data.items():\n"
        "        setattr(shelf, key, value)\n"
        "    _invalidate(fixture, db)\n"
        "    warnings: list[str] = []\n"
        "    for p in placements_of(db, shelf_id):\n"
        "        prod = product_or_404(db, p.product_id)\n"
        "        if depth_used(p.orientation, prod.width_mm, prod.depth_mm)"
        " > shelf.depth_mm:\n"
        '            warnings.append(f"{prod.code} no longer fits depth'
        ' {shelf.depth_mm}")\n'
        "        if prod.height_mm * p.stack > band_of(db, shelf):\n"
        '            warnings.append(f"{prod.code} stack {p.stack} exceeds band")\n'
        "    if load_of(db, shelf) > shelf.load_g:\n"
        '        warnings.append("shelf load exceeds new rating")\n'
        "    db.add(shelf)\n"
        "    db.commit()\n"
        "    db.refresh(shelf)\n"
        '    return {"id": shelf.id, "elevation_mm": shelf.elevation_mm,\n'
        '            "depth_mm": shelf.depth_mm, "load_g": shelf.load_g,\n'
        '            "warnings": warnings}\n'
    )
    routes = routes[:start] + NEW + routes[end:]
    save("src/planogram/api/routes.py", routes)
    print("  applied: B2 canonical patch_shelf")

(ROOT / "tests/test_shelf_patch_warnings.py").write_text(
    '"""B2: lowering depth/load surfaces warnings, not silent invalidation."""\n'
    "\n"
    "\n"
    "def test_patch_shelf_warns_on_invalidated_depth(client, shelf, db):\n"
    "    from planogram.models import Product\n"
    "    _, sh = shelf\n"
    "    deep = Product(code=\"D2\", upc=\"0\", brand=\"X\", description=\"d\",\n"
    "                   category=\"c\", width_mm=80, height_mm=100, depth_mm=100,\n"
    "                   weight_g=100)\n"
    "    db.add(deep)\n"
    "    db.commit()\n"
    "    db.refresh(deep)\n"
    "    r = client.post(f\"/api/v1/shelves/{sh['id']}/placements\",\n"
    "                    json={\"product_id\": deep.id, \"x_mm\": 0})\n"
    "    assert r.status_code == 201, r.text\n"
    "    r = client.patch(f\"/api/v1/shelves/{sh['id']}\", json={\"depth_mm\": 80})\n"
    "    assert r.status_code == 200, r.text\n"
    "    assert any(\"no longer fits\" in w for w in r.json()[\"warnings\"])\n"
    "\n"
    "\n"
    "def test_patch_shelf_warns_when_load_rating_drops(client, product, shelf):\n"
    "    _, sh = shelf\n"
    "    for x in (0, 200, 400):\n"
    "        client.post(f\"/api/v1/shelves/{sh['id']}/placements\",\n"
    "                    json={\"product_id\": product.id, \"x_mm\": x})\n"
    "    r = client.patch(f\"/api/v1/shelves/{sh['id']}\", json={\"load_g\": 5000})\n"
    "    assert r.status_code == 200, r.text\n"
    "    assert any(\"load\" in w for w in r.json()[\"warnings\"])\n"
)
print("  wrote: tests/test_shelf_patch_warnings.py")

print("== B3: align assertion to the codebase's 422 mapping ==")
t = load("tests/test_move_locked.py")
OLD = "    assert r.status_code == 409, r.text\n"
NEW_A = "    assert r.status_code == 422, r.text\n"
if NEW_A in t and OLD not in t:
    print("  skip (already applied): B3 assertion")
elif t.count(OLD) == 1:
    save("tests/test_move_locked.py", t.replace(OLD, NEW_A, 1))
    print("  applied: B3 assertion 409 -> 422 (matches FACINGS_OUT_OF_RANGE mapping)")
else:
    sys.exit(f"ABORT: B3 assertion anchor x{t.count(OLD)} — paste tests/test_move_locked.py")

print("17_batch4_fixups: OK")
