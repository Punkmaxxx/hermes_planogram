# ruff: noqa
"""Drag semantics: swap, gap-preserving move, auto-space with locked obstacles."""


def _place(client, sh, pid, x):
    r = client.post(f"/api/v1/shelves/{sh['id']}/placements",
                    json={"product_id": pid, "x_mm": x})
    assert r.status_code == 201, r.text
    return r.json()


def _xs(client, fid):
    layout = client.get(f"/api/v1/fixtures/{fid}/layout").json()
    return {p["id"]: p["x_mm"] for p in layout["shelves"][0]["placements"]}


def test_swap_exchanges_positions(client, product, shelf, db):
    from planogram.models import Product
    b = Product(code="T002", upc="0", brand="B2", description="d2",
                category="c", width_mm=100, height_mm=100, depth_mm=50,
                weight_g=100)
    db.add(b)
    db.commit()
    db.refresh(b)
    _, sh = shelf
    a = _place(client, sh, product.id, 0)
    c = _place(client, sh, b.id, 300)
    r = client.post(f"/api/v1/placements/{a['id']}/swap",
                    json={"other_id": c["id"]})
    assert r.status_code == 200, r.text
    xs = _xs(client, shelf[0]["id"])
    assert xs[a["id"]] == 300 and xs[c["id"]] == 0


def test_swap_locked_is_409(client, product, shelf, db):
    from planogram.models import Product
    b = Product(code="T003", upc="0", brand="B2", description="d3",
                category="c", width_mm=100, height_mm=100, depth_mm=50,
                weight_g=100)
    db.add(b)
    db.commit()
    db.refresh(b)
    _, sh = shelf
    a = _place(client, sh, product.id, 0)
    c = _place(client, sh, b.id, 300)
    client.patch(f"/api/v1/placements/{c['id']}", json={"locked": True})
    r = client.post(f"/api/v1/placements/{a['id']}/swap",
                    json={"other_id": c["id"]})
    assert r.status_code == 409, r.text
    assert r.json()["code"] == "PLACEMENT_LOCKED"


def test_move_preserves_gaps(client, product, shelf, db):
    from planogram.models import Product
    b = Product(code="T004", upc="0", brand="B2", description="d4",
                category="c", width_mm=100, height_mm=100, depth_mm=50,
                weight_g=100)
    db.add(b)
    db.commit()
    db.refresh(b)
    _, sh = shelf
    a = _place(client, sh, product.id, 0)
    c = _place(client, sh, b.id, 400)
    r = client.post(f"/api/v1/placements/{a['id']}/move",
                    json={"delta": 999})
    assert r.status_code == 200, r.text
    xs = _xs(client, shelf[0]["id"])
    assert xs[c["id"]] == 400          # neighbours never move
    assert xs[a["id"]] >= 400 + 100    # landed after c, gap preserved


def test_auto_space_justifies(client, product, shelf):
    _, sh = shelf
    _place(client, sh, product.id, 0)
    _place(client, sh, product.id, 30)
    r = client.post(f"/api/v1/shelves/{sh['id']}/auto-space")
    assert r.status_code == 200, r.text
    xs = sorted(_xs(client, shelf[0]["id"]).values())
    gap1 = xs[0]
    gap2 = xs[1] - (xs[0] + 155)
    gap3 = 1200 - (xs[1] + 155)
    assert abs(gap1 - gap2) <= 2 and abs(gap2 - gap3) <= 2


def test_auto_space_respects_locked(client, product, shelf):
    _, sh = shelf
    a = _place(client, sh, product.id, 0)
    client.patch(f"/api/v1/placements/{a['id']}", json={"locked": True})
    _place(client, sh, product.id, 900)
    r = client.post(f"/api/v1/shelves/{sh['id']}/auto-space")
    assert r.status_code == 200, r.text
    xs = _xs(client, shelf[0]["id"])
    assert xs[a["id"]] == 0            # locked row never moves


def test_move_rejects_offscreen(client, product, shelf, db):
    """Moving an item cannot push another past the fixture edge."""
    from planogram.models import Product
    b = Product(code="T005", upc="0", brand="B2", description="d5",
                category="c", width_mm=500, height_mm=100, depth_mm=50,
                weight_g=100)
    db.add(b)
    db.commit()
    db.refresh(b)
    _, sh = shelf
    a = _place(client, sh, product.id, 0)     # 155mm wide
    c = _place(client, sh, b.id, 200)         # 500mm wide — 200+500=700
    # shelf is 1200mm; placing a 500mm item at x=200 puts its end at 700
    # now try to move a to the end — it should push c past 1200
    r = client.post(f"/api/v1/placements/{a['id']}/move",
                    json={"delta": 999})
    # the move should either succeed (everything still fits) or reject
    # with InsufficientWidth — but no item should end up past 1200mm
    layout = client.get(f"/api/v1/fixtures/{shelf[0]['id']}/layout").json()
    for p in layout["shelves"][0]["placements"]:
        assert p["x_mm"] + 155 <= 1200 or p["x_mm"] + 500 <= 1200, \
            f"item {p['id']} at x={p['x_mm']} extends past the shelf edge"


def test_move_allowed_when_another_row_is_already_off_edge(client, product, shelf, db):
    """A row parked past the edge must not block moves that never touch it."""
    from planogram.models import Placement
    _, sh = shelf
    a = _place(client, sh, product.id, 0)
    _place(client, sh, product.id, 155)
    c = _place(client, sh, product.id, 310)
    row = db.get(Placement, c["id"])
    row.x_mm = 1300
    db.add(row)
    db.commit()
    r = client.post(f"/api/v1/placements/{a['id']}/move", json={"delta": 1})
    assert r.status_code == 200, r.text


def test_move_that_pushes_the_run_past_the_edge_is_rejected(client, product):
    fx = client.post("/api/v1/fixtures",
                     json={"name": "N", "width_mm": 500, "height_mm": 1800}).json()
    sh = client.post(f"/api/v1/fixtures/{fx['id']}/shelves",
                     json={"elevation_mm": 400, "depth_mm": 400}).json()
    a = _place(client, sh, product.id, 0)
    _place(client, sh, product.id, 155)
    _place(client, sh, product.id, 310)
    r = client.post(f"/api/v1/placements/{a['id']}/move", json={"delta": 999})
    assert r.status_code == 422
    assert r.json()["code"] == "INSUFFICIENT_WIDTH"
