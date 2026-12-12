# ruff: noqa: ANN001, ANN002, ANN003, ANN201, E501, E701, E702
"""B3: locked rows stay put; unlocked rows pack around them."""


def test_move_preserves_locked_rows(client, product, shelf):
    _, sh = shelf
    for x in (0, 155, 310):
        r = client.post(f"/api/v1/shelves/{sh['id']}/placements",
                        json={"product_id": product.id, "x_mm": x})
        assert r.status_code == 201, r.text
    lock = client.patch("/api/v1/placements/2", json={"locked": True})
    assert lock.status_code == 200, lock.text
    moved = client.post("/api/v1/placements/1/move", json={"delta": 2})
    assert moved.status_code == 200, moved.text
    fx_id = shelf[0]["id"]
    layout = client.get(f"/api/v1/fixtures/{fx_id}/layout").json()
    xs = {p["id"]: p["x_mm"] for p in layout["shelves"][0]["placements"]}
    assert xs[2] == 155  # locked row never moved
    assert xs[3] == 310  # C stays put — gap preserved
    assert xs[1] == 465  # A lands after C (310 + 155)


def test_move_refuses_locked_placement(client, product, shelf):
    client.post(f"/api/v1/shelves/{shelf[1]['id']}/placements",
                json={"product_id": product.id, "x_mm": 0})
    client.patch("/api/v1/placements/1", json={"locked": True})
    r = client.post("/api/v1/placements/1/move", json={"delta": 1})
    assert r.status_code == 409, r.text
    assert r.json()["code"] == "PLACEMENT_LOCKED"
