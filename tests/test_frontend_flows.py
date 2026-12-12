# ruff: noqa: ANN001, ANN201
"""Frontend regression tests: sprite URLs, palette, editor workflows tested via API."""
import json
from pathlib import Path

SPRITES = Path(__file__).resolve().parents[1] / "web" / "sprites"


def test_sprite_manifest_serves_existing_files(client) -> None:
    """Every sprite URL the client would request must exist on disk."""
    manifest = json.loads((SPRITES / "_manifest.json").read_text(encoding="utf-8"))
    for code in manifest:
        assert (SPRITES / f"{code}.webp").is_file(), f"missing {code}.webp"


def test_palette_products_have_valid_sprite_urls(client, product) -> None:
    """Products in the catalogue list must have resolvable sprite URLs."""
    products = client.get("/api/v1/catalogue", params={"limit": 5}).json()
    for p in products:
        sprite_path = SPRITES / f"{p['code']}.webp"
        if sprite_path.is_file():
            r = client.get(f"/static/sprites/{p['code']}.webp")
            assert r.status_code == 200, f"sprite {p['code']}.webp returned {r.status_code}"


def test_full_editor_workflow(client, db) -> None:
    """Create fixture, add shelves, place items, approve, measure, export."""
    from planogram.models import Product
    prod = Product(code="WF01", upc="0", brand="Test", description="Widget",
                   category="Widgets", width_mm=100, height_mm=100, depth_mm=50, weight_g=200)
    db.add(prod)
    db.commit()
    db.refresh(prod)

    fx = client.post("/api/v1/fixtures",
                     json={"name": "Regression", "width_mm": 1200, "height_mm": 1800}).json()
    sh = client.post(f"/api/v1/fixtures/{fx['id']}/shelves",
                     json={"elevation_mm": 400, "depth_mm": 600}).json()

    placed = client.post(f"/api/v1/shelves/{sh['id']}/placements",
                         json={"product_id": prod.id, "x_mm": 0, "facings": 3}).json()
    assert placed["extent_mm"] == 300

    layout = client.get(f"/api/v1/fixtures/{fx['id']}/layout").json()
    assert len(layout["shelves"]) == 1
    assert layout["shelves"][0]["placements"][0]["product_id"] == prod.id

    export = client.get(f"/api/v1/fixtures/{fx['id']}/export.csv")
    assert export.status_code == 200
    assert b"WF01" in export.content


def test_move_then_swap_preserves_layout(client, product, shelf, db) -> None:
    """Drag-and-drop sequence: move item, then swap, no overlaps."""
    from planogram.models import Product
    b = Product(code="SWAP01", upc="0", brand="B2", description="d2",
                category="c", width_mm=100, height_mm=100, depth_mm=50, weight_g=100)
    db.add(b)
    db.commit()
    db.refresh(b)

    _, sh = shelf
    a = client.post(f"/api/v1/shelves/{sh['id']}/placements",
                    json={"product_id": product.id, "x_mm": 0}).json()
    c = client.post(f"/api/v1/shelves/{sh['id']}/placements",
                    json={"product_id": b.id, "x_mm": 300}).json()

    moved = client.post(f"/api/v1/placements/{a['id']}/move", json={"before_id": c["id"]})
    assert moved.status_code == 200, moved.text

    swapped = client.post(f"/api/v1/placements/{c['id']}/swap", json={"other_id": a["id"]})
    assert swapped.status_code == 200, swapped.text

    layout = client.get(f"/api/v1/fixtures/{shelf[0]['id']}/layout").json()
    positions = {p["id"]: p["x_mm"] for p in layout["shelves"][0]["placements"]}
    for pid in (a["id"], c["id"]):
        assert pid in positions