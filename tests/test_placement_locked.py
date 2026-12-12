# ruff: noqa: ANN001, ANN002, ANN003, ANN201, E501, E701, E702
"""A12: locked placements refuse edits and moves with PLACEMENT_LOCKED."""


def test_patch_locked_refuses(client, product, shelf):
    _, sh = shelf
    r = client.post(f"/api/v1/shelves/{sh['id']}/placements",
                 json={"product_id": product.id, "x_mm": 0})
    assert r.status_code == 201, r.text
    client.patch("/api/v1/placements/1", json={"locked": True})
    r = client.patch("/api/v1/placements/1", json={"facings": 2})
    assert r.status_code == 409, r.text
    assert r.json()["code"] == "PLACEMENT_LOCKED"


def test_move_locked_refuses(client, product, shelf):
    _, sh = shelf
    client.post(f"/api/v1/shelves/{sh['id']}/placements",
             json={"product_id": product.id, "x_mm": 0})
    client.patch("/api/v1/placements/1", json={"locked": True})
    r = client.post("/api/v1/placements/1/move", json={"delta": 1})
    assert r.status_code == 409, r.text
    assert r.json()["code"] == "PLACEMENT_LOCKED"
