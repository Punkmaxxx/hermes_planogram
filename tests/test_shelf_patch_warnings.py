# ruff: noqa: ANN001, ANN002, ANN003, ANN201, E501, E701, E702
"""B2: lowering depth/load surfaces warnings, not silent invalidation."""


def test_patch_shelf_warns_on_invalidated_depth(client, shelf, db):
    from planogram.models import Product
    _, sh = shelf
    deep = Product(code="D2", upc="0", brand="X", description="d",
                   category="c", width_mm=80, height_mm=100, depth_mm=100,
                   weight_g=100)
    db.add(deep)
    db.commit()
    db.refresh(deep)
    r = client.post(f"/api/v1/shelves/{sh['id']}/placements",
                    json={"product_id": deep.id, "x_mm": 0})
    assert r.status_code == 201, r.text
    r = client.patch(f"/api/v1/shelves/{sh['id']}", json={"depth_mm": 80})
    assert r.status_code == 200, r.text
    assert any("no longer fits" in w for w in r.json()["warnings"])


def test_patch_shelf_warns_when_load_rating_drops(client, product, shelf):
    _, sh = shelf
    for x in (0, 200, 400):
        client.post(f"/api/v1/shelves/{sh['id']}/placements",
                    json={"product_id": product.id, "x_mm": x})
    r = client.patch(f"/api/v1/shelves/{sh['id']}", json={"load_g": 5000})
    assert r.status_code == 200, r.text
    assert any("load" in w for w in r.json()["warnings"])
