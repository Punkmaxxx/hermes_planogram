# ruff: noqa: ANN001, ANN002, ANN003, ANN201, E501, E701, E702
def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_catalogue_filters(client, product):
    assert len(client.get("/api/v1/catalogue").json()) == 1
    assert client.get("/api/v1/catalogue", params={"brand": "Nope"}).json() == []


def test_place_then_overflow(client, product, shelf):
    fx, sh = shelf
    first = client.post(f"/api/v1/shelves/{sh['id']}/placements",
                        json={"product_id": product.id, "x_mm": 0, "facings": 6})
    assert first.status_code == 201
    again = client.post(f"/api/v1/shelves/{sh['id']}/placements",
                        json={"product_id": product.id, "x_mm": 0, "facings": 6})
    assert again.status_code == 422
    assert again.json()["code"] == "INSUFFICIENT_WIDTH"


def test_too_deep_rejected(client, shelf, db):
    from planogram.models import Product
    deep = Product(code="D1", upc="0", brand="X", description="d", category="c",
                   width_mm=80, height_mm=100, depth_mm=900, weight_g=100)
    db.add(deep); db.commit(); db.refresh(deep)
    _, sh = shelf
    r = client.post(f"/api/v1/shelves/{sh['id']}/placements", json={"product_id": deep.id, "x_mm": 0})
    assert r.json()["code"] == "DEPTH_EXCEEDS_SHELF"


def test_problem_json_shape(client):
    r = client.post("/api/v1/fixtures", json={"name": "", "width_mm": 10, "height_mm": 10})
    body = r.json()
    assert r.status_code == 422
    assert body["status"] == 422


def test_missing_shelf_is_404(client):
    assert client.post("/api/v1/shelves/999/placements", json={"product_id": 1, "x_mm": 0}).status_code == 404


def test_autofill_and_apply(client, product, shelf):
    _, sh = shelf
    prop = client.post(f"/api/v1/shelves/{sh['id']}/autofill").json()
    assert prop["items"]
    applied = client.post(f"/api/v1/proposals/{prop['proposal_id']}/apply", json={"accept": None})
    assert applied.json()["applied"] >= 1


def test_approve_blocked_by_hard_rule(client, product, shelf):
    _, sh = shelf
    client.post("/api/v1/rules", json={"kind": "min_facings", "severity": "hard", "param": 3})
    client.post(f"/api/v1/shelves/{sh['id']}/placements", json={"product_id": product.id, "x_mm": 0, "facings": 1})
    r = client.post(f"/api/v1/fixtures/{sh['id'] and shelf[0]['id']}/approve")
    assert r.status_code == 409
    assert r.json()["code"] == "HARD_RULE_VIOLATION"


def test_rules_crud(client):
    created = client.post("/api/v1/rules", json={"kind": "max_facings", "param": 4}).json()
    assert client.patch(f"/api/v1/rules/{created['id']}", json={"kind": "max_facings", "param": 2}).json()["param"] == 2
    assert client.delete(f"/api/v1/rules/{created['id']}").status_code == 204


def test_apply_twice_is_refused(client, product, shelf):
    _, sh = shelf
    prop = client.post(f"/api/v1/shelves/{sh['id']}/autofill").json()
    first = client.post(f"/api/v1/proposals/{prop['proposal_id']}/apply", json={"accept": None})
    assert first.status_code == 201
    again = client.post(f"/api/v1/proposals/{prop['proposal_id']}/apply", json={"accept": None})
    assert again.status_code == 409
    assert again.json()["code"] == "PROPOSAL_ALREADY_APPLIED"


def test_delete_shelf_removes_its_proposals(client, product, shelf, db):
    from sqlmodel import select

    from planogram.models import ProposalRow
    _, sh = shelf
    client.post(f"/api/v1/shelves/{sh['id']}/autofill")
    assert db.exec(select(ProposalRow)).all()
    assert client.delete(f"/api/v1/shelves/{sh['id']}").status_code == 204
    assert db.exec(select(ProposalRow)).all() == []


def test_shelf_depth_defaults_to_600(client):
    fx = client.post("/api/v1/fixtures", json={"name": "B", "width_mm": 1200, "height_mm": 1800}).json()
    sh = client.post(f"/api/v1/fixtures/{fx['id']}/shelves", json={"elevation_mm": 300}).json()
    assert sh["depth_mm"] == 600


def test_facings_bound_is_six(client, product, shelf):
    _, sh = shelf
    r = client.post(f"/api/v1/shelves/{sh['id']}/placements",
                    json={"product_id": product.id, "x_mm": 0, "facings": 7})
    assert r.status_code == 422


def test_edit_returns_fixture_to_draft(client, product, shelf):
    fx, sh = shelf
    client.post(f"/api/v1/fixtures/{fx['id']}/approve")
    assert client.get(f"/api/v1/fixtures/{fx['id']}").json()["status"] == "approved"
    client.post(f"/api/v1/shelves/{sh['id']}/placements", json={"product_id": product.id, "x_mm": 0})
    assert client.get(f"/api/v1/fixtures/{fx['id']}").json()["status"] == "draft"


def test_findings_shape(client, product, shelf):
    _, sh = shelf
    client.post("/api/v1/rules", json={"kind": "min_facings", "severity": "hard", "param": 3})
    client.post(f"/api/v1/shelves/{sh['id']}/placements",
                json={"product_id": product.id, "x_mm": 0, "facings": 1})
    found = client.get(f"/api/v1/shelves/{sh['id']}/findings").json()
    assert found and set(found[0]) == {"rule_type", "severity", "message", "placement_ids"}
    assert isinstance(found[0]["placement_ids"], list)


def test_catalogue_paginates(client, db):
    from planogram.models import Product
    for n in range(5):
        db.add(Product(code=f"P{n}", upc="", brand="Zed", description=f"d{n}",
                       category="c", width_mm=80, height_mm=100, depth_mm=50, weight_g=100))
    db.commit()
    page = client.get("/api/v1/catalogue", params={"limit": 2, "offset": 2}).json()
    assert len(page) == 2
    assert [p["description"] for p in page] == ["d2", "d3"]
    assert len(client.get("/api/v1/catalogue", params={"limit": 2}).json()) == 2
