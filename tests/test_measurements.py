# ruff: noqa: ANN001, ANN002, ANN003, ANN201, E501, E701, E702
"""Batch B: the measure queue and the verified promotion."""


def test_pending_queue_lists_unverified(client, product):
    r = client.get("/api/v1/products/pending-measurements")
    assert r.status_code == 200, r.text
    codes = [p["code"] for p in r.json()]
    assert product.code in codes
    assert all(p["verified"] is False for p in r.json())


def test_measurements_promote_to_verified(client, product):
    r = client.patch(f"/api/v1/products/{product.id}/measurements",
                     json={"width_mm": 150, "height_mm": 200,
                           "depth_mm": 55, "weight_g": 380})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["verified"] is True
    assert body["width_mm"] == 150
    assert body["measured_at"]
    codes = [p["code"] for p in client.get(
        "/api/v1/products/pending-measurements").json()]
    assert product.code not in codes


def test_empty_measurements_rejected(client, product):
    r = client.patch(f"/api/v1/products/{product.id}/measurements", json={})
    assert r.status_code == 422, r.text
    assert r.json()["code"] == "VALIDATION_FAILED"
