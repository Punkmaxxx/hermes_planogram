# ruff: noqa
#!/usr/bin/env python3
"""A3+A5+A8 patches. Reads models.py to learn the canonical pre-approval status."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ROUTES = ROOT / "src/planogram/api/routes.py"


def load(rel: str) -> str:
    return (ROOT / rel).read_text()


def save(rel: str, text: str) -> None:
    (ROOT / rel).write_text(text)


def swap(rel: str, old: str, new: str, label: str, expect: int = 1) -> None:
    text = load(rel)
    if old not in text and new in text:
        print(f"  skip (already applied): {label}")
        return
    n = text.count(old)
    if n != expect:
        sys.exit(f"ABORT: {label}: anchor matched {n} times in {rel} (expected {expect}).")
    save(rel, text.replace(old, new))
    print(f"  applied: {label}")


# Canonical pre-approval status comes from the model, not a guess.
models = load("src/planogram/models.py")
m = (re.search(r'status:\s*str\s*=\s*Field\([^)]*?default\s*=\s*"([^"]+)"', models, re.S)
     or re.search(r'status:\s*str\s*=\s*"([^"]+)"', models))
if not m:
    sys.exit("ABORT: Fixture.status default not found in models.py - paste it to Venice.")
STATUS = m.group(1)
print(f"  fixture pre-approval status: {STATUS!r}")

# A5 helper.
swap("src/planogram/api/routes.py",
     'router = APIRouter(prefix="/api/v1")\n',
     'router = APIRouter(prefix="/api/v1")\n\n\n'
     "def _invalidate(db: Session, fixture: Fixture) -> None:\n"
     '    """Editing a layout after approval voids the approval."""\n'
     '    if fixture.status == "approved":\n'
     f'        fixture.status = "{STATUS}"\n'
     "        db.add(fixture)\n",
     "A5 _invalidate helper")

# A5 call sites.
swap("src/planogram/api/routes.py",
     "    placement = Placement(shelf_id=shelf_id, x_mm=x, **body.model_dump(exclude={\"x_mm\"}))\n"
     "    db.add(placement)\n",
     "    placement = Placement(shelf_id=shelf_id, x_mm=x, **body.model_dump(exclude={\"x_mm\"}))\n"
     "    db.add(placement)\n"
     "    _invalidate(db, fixture)\n",
     "A5 place() invalidates")

swap("src/planogram/api/routes.py",
     '    p.locked = data.get("locked", p.locked)\n',
     '    p.locked = data.get("locked", p.locked)\n'
     "    _invalidate(db, fixture)\n",
     "A5 patch_placement() invalidates")

swap("src/planogram/api/routes.py",
     "def delete_placement(placement_id: int, db: Session = Depends(db_dep)) -> Response:\n"
     "    p = db.get(Placement, placement_id)\n"
     "    if p is None:\n"
     '        raise NotFound(f"placement {placement_id} not found")\n'
     "    db.delete(p)\n",
     "def delete_placement(placement_id: int, db: Session = Depends(db_dep)) -> Response:\n"
     "    p = db.get(Placement, placement_id)\n"
     "    if p is None:\n"
     '        raise NotFound(f"placement {placement_id} not found")\n'
     "    shelf = shelf_or_404(db, p.shelf_id)\n"
     "    fixture = fixture_or_404(db, shelf.fixture_id)\n"
     "    _invalidate(db, fixture)\n"
     "    db.delete(p)\n",
     "A5 delete_placement() invalidates")

swap("src/planogram/api/routes.py",
     "    shelf_or_404(db, shelf_id)\n"
     "    for p in placements_of(db, shelf_id):\n"
     "        db.delete(p)\n"
     "    db.commit()\n",
     "    shelf = shelf_or_404(db, shelf_id)\n"
     "    fixture = fixture_or_404(db, shelf.fixture_id)\n"
     "    _invalidate(db, fixture)\n"
     "    for p in placements_of(db, shelf_id):\n"
     "        db.delete(p)\n"
     "    db.commit()\n",
     "A5 clear_shelf() invalidates")

swap("src/planogram/api/routes.py",
     '    if new_index == index:\n        return {"moved": 0}\n',
     '    if new_index == index:\n        return {"moved": 0}\n'
     "    _invalidate(db, fixture)\n",
     "A5 move_placement() invalidates")

swap("src/planogram/api/routes.py",
     '        raise TooTall(f"elevation {inch(elevation)} outside height {inch(fixture.height_mm)}")\n',
     '        raise TooTall(f"elevation {inch(elevation)} outside height {inch(fixture.height_mm)}")\n'
     "    _invalidate(db, fixture)\n",
     "A5 patch_shelf() invalidates")

# A8: apply re-validates the band, not just depth/load/width.
swap("src/planogram/api/routes.py",
     '        prod = product_or_404(db, item["product_id"])\n'
     '        deep = units_deep(shelf.depth_mm, depth_used("front", prod.width_mm, prod.depth_mm))\n',
     '        prod = product_or_404(db, item["product_id"])\n'
     '        if prod.height_mm * item["stack"] > band_of(db, shelf):\n'
     '            skipped.append({"product_id": prod.id, "reason": "stack exceeds band"})\n'
     "            continue\n"
     '        deep = units_deep(shelf.depth_mm, depth_used("front", prod.width_mm, prod.depth_mm))\n',
     "A8 apply_proposal band re-check")

# A3: consume the proposal so it cannot be applied twice.
swap("src/planogram/api/routes.py",
     '        headroom -= added\n        applied += 1\n    db.commit()\n'
     '    return {"applied": applied, "skipped": skipped}\n',
     '        headroom -= added\n        applied += 1\n'
     "    if applied:\n"
     "        _invalidate(db, fixture)\n"
     "    db.delete(row)  # consume: a proposal can only be applied once\n"
     "    db.commit()\n"
     '    return {"applied": applied, "skipped": skipped}\n',
     "A3 apply_proposal consumes the row")

# Tests: self-contained via dependency override; no reliance on conftest details.
status_expr = 'Fixture.model_fields["status"].get_default(call_default_factory=True)'
(ROOT / "tests/test_lifecycle_api.py").write_text(f'''"""A3/A5 behaviour at the API edge: approval invalidation and proposal consumption."""
from __future__ import annotations

import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlmodel import SQLModel, Session, create_engine

from planogram.api import routes
from planogram.main import app
from planogram.models import Fixture, Product


def default_status() -> str:
    return {status_expr}


@pytest.fixture()
def api():
    tmp = Path(tempfile.mkdtemp(prefix="plano-lifecycle-"))
    engine = create_engine(
        f"sqlite:///{{tmp / 't.db'}}", connect_args={{"check_same_thread": False}}
    )
    SQLModel.metadata.create_all(engine)
    with Session(engine) as s:
        s.add(Fixture(name="Gondola", width_mm=1200, height_mm=1800,
                      status=default_status()))
        fields = set(Product.model_fields)
        row = dict(code="T1", upc="", brand="B", description="D", category="C",
                   width_mm=80, height_mm=120, depth_mm=40, weight_g=200,
                   velocity=10.0, margin=0.3, verified=False)
        for optional in ("format", "source_url", "sprite", "image_url"):
            if optional in fields:
                row[optional] = ""
        s.add(Product(**row))
        s.commit()

    def override():
        with Session(engine) as s:
            yield s

    app.dependency_overrides[routes.db_dep] = override
    yield TestClient(app)
    app.dependency_overrides.clear()


def _fixture_with_shelf(api: TestClient) -> tuple[int, int]:
    fid = api.post("/api/v1/fixtures",
                   json={{"name": "G", "width_mm": 1200, "height_mm": 1800}}).json()["id"]
    sid = api.post(f"/api/v1/fixtures/{{fid}}/shelves",
                   json={{"elevation_mm": 100}}).json()["id"]
    return fid, sid


def test_edit_after_approval_resets_status(api: TestClient) -> None:
    fid, sid = _fixture_with_shelf(api)
    r = api.post(f"/api/v1/shelves/{{sid}}/placements",
                 json={{"product_id": 1, "x_mm": 0, "facings": 1, "stack": 1}})
    assert r.status_code == 201, r.text
    assert api.post(f"/api/v1/fixtures/{{fid}}/approve").json()["status"] == "approved"
    api.patch(f"/api/v1/shelves/{{sid}}", json={{"elevation_mm": 200}})
    assert api.get(f"/api/v1/fixtures/{{fid}}").json()["status"] == default_status()


def test_delete_placement_after_approval_resets_status(api: TestClient) -> None:
    fid, sid = _fixture_with_shelf(api)
    api.post(f"/api/v1/shelves/{{sid}}/placements",
             json={{"product_id": 1, "x_mm": 0, "facings": 1, "stack": 1}})
    api.post(f"/api/v1/fixtures/{{fid}}/approve")
    api.delete(f"/api/v1/placements/1")
    assert api.get(f"/api/v1/fixtures/{{fid}}").json()["status"] == default_status()


def test_proposal_cannot_be_applied_twice(api: TestClient) -> None:
    fid, sid = _fixture_with_shelf(api)
    proposal = api.post(f"/api/v1/shelves/{{sid}}/autofill").json()
    assert proposal["items"], proposal
    pid = proposal["proposal_id"]
    first = api.post(f"/api/v1/proposals/{{pid}}/apply", json={{}})
    assert first.status_code == 201, first.text
    assert first.json()["applied"] == 1
    second = api.post(f"/api/v1/proposals/{{pid}}/apply", json={{}}))
    assert second.status_code == 404, second.text
''')
print("  wrote: tests/test_lifecycle_api.py")
print("03_fix_lifecycle: OK")
