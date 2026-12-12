# ruff: noqa: ANN001, ANN201
"""High-priority fixes: duplicate elevations, revalidation, left-side gap."""


def test_duplicate_shelf_elevation_rejected(client) -> None:
    fx = client.post("/api/v1/fixtures",
                     json={"name": "Dup test", "width_mm": 1200, "height_mm": 1800}).json()
    client.post(f"/api/v1/fixtures/{fx['id']}/shelves",
                json={"elevation_mm": 400, "depth_mm": 400})
    r = client.post(f"/api/v1/fixtures/{fx['id']}/shelves",
                    json={"elevation_mm": 400, "depth_mm": 400})
    assert r.status_code == 422
    assert "duplicate" in r.text.lower() or "already" in r.text.lower()


def test_patch_shelf_elevation_invalidates_lower_shelf(client, product, shelf) -> None:
    fixture, sh = shelf
    upper = client.post(f"/api/v1/fixtures/{fixture['id']}/shelves",
                        json={"elevation_mm": 800, "depth_mm": 400}).json()
    client.post(f"/api/v1/shelves/{sh['id']}/placements",
                json={"product_id": product.id, "x_mm": 0})
    client.post(f"/api/v1/fixtures/{fixture['id']}/approve")
    assert client.get(f"/api/v1/fixtures/{fixture['id']}").json()["status"] == "approved"

    # Moving upper shelf down to 500 shrinks lower shelf's band from 1400 to 100
    client.patch(f"/api/v1/shelves/{upper['id']}", json={"elevation_mm": 500})
    assert client.get(f"/api/v1/fixtures/{fixture['id']}").json()["status"] == "draft"


def test_patch_placement_grow_does_not_overlap_left(client, product, shelf, db) -> None:
    from planogram.models import Product
    b = Product(code="WIDE01", upc="0", brand="B", description="Wide",
                category="c", width_mm=200, height_mm=100, depth_mm=50, weight_g=100)
    db.add(b)
    db.commit()
    db.refresh(b)
    _, sh = shelf
    left = client.post(f"/api/v1/shelves/{sh['id']}/placements",
                       json={"product_id": b.id, "x_mm": 0}).json()
    right = client.post(f"/api/v1/shelves/{sh['id']}/placements",
                        json={"product_id": product.id, "x_mm": 250}).json()

    # Grow right placement — should snap left to nearest slot
    r = client.patch(f"/api/v1/placements/{right['id']}", json={"facings": 5})
    assert r.status_code == 200, r.text
    layout = client.get(f"/api/v1/fixtures/{shelf[0]['id']}/layout").json()
    positions = {p["id"]: p for p in layout["shelves"][0]["placements"]}
    le = positions[left["id"]]["x_mm"] + positions[left["id"]]["extent_mm"]
    assert le <= positions[right["id"]]["x_mm"]