# ruff: noqa: ANN001, ANN002, ANN003, ANN201, E501, E701, E702
def test_csv_has_header_and_row(client, product, shelf):
    _, sh = shelf
    client.post(f"/api/v1/shelves/{sh['id']}/placements", json={"product_id": product.id, "x_mm": 0})
    r = client.get(f"/api/v1/fixtures/{shelf[0]['id']}/export.csv")
    assert r.status_code == 200
    assert r.text.startswith("elevation_mm")
    assert "Late July" in r.text


def test_pack_html_renders(client, product, shelf):
    _, sh = shelf
    client.post(f"/api/v1/shelves/{sh['id']}/placements", json={"product_id": product.id, "x_mm": 0})
    r = client.get(f"/api/v1/fixtures/{shelf[0]['id']}/pack.html")
    assert r.status_code == 200
    assert "elevation pack" in r.text
