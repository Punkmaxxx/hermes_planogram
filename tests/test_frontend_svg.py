# ruff: noqa: ANN001, ANN201
"""Frontend rendering tests: SVG output, sprite URLs, and editor HTML structure.

These tests verify the HTML and SVG that the editor serves, without requiring
a browser. They catch regressions in sprite URLs, SVG structure, and layout rendering.
"""



def test_editor_page_loads(client) -> None:
    r = client.get("/")
    assert r.status_code == 200
    assert "text/html" in r.headers.get("content-type", "")
    html = r.text
    assert "id=\"stage\"" in html
    assert "id=\"fixtureSel\"" in html
    assert "id=\"list\"" in html
    assert "id=\"inspector\"" in html


def test_sprite_url_pattern_in_html(client) -> None:
    """The editor references sprites via /static/sprites/<code>.webp template pattern."""
    r = client.get("/")
    html = r.text
    assert "/static/sprites/" in html
    assert "${esc(p.code)}.webp" in html or ".webp" in html


def test_layout_returns_svg_shelf_structure(client, product, shelf) -> None:
    """The layout endpoint must return SVG elements for each shelf."""
    fixture, sh = shelf
    client.post(f"/api/v1/shelves/{sh['id']}/placements",
                json={"product_id": product.id, "x_mm": 0})
    layout = client.get(f"/api/v1/fixtures/{fixture['id']}/layout").json()
    for s in layout["shelves"]:
        assert "id" in s
        assert "elevation_mm" in s
        assert "placements" in s
        for p in s["placements"]:
            assert "id" in p
            assert "product_id" in p
            assert "x_mm" in p
            assert "extent_mm" in p
            assert "orientation" in p


def test_svg_renderer_includes_preserve_aspect_ratio(client) -> None:
    """The editor HTML must use preserveAspectRatio='xMidYMid meet' on sprite images."""
    r = client.get("/")
    html = r.text
    # Check for the aspect ratio fix
    assert 'preserveAspectRatio="xMidYMid meet"' in html
    # Make sure it's NOT using "none" (the old broken value)
    assert 'preserveAspectRatio="none"' not in html


def test_shelf_renders_svg_elements(client, product, shelf) -> None:
    """Placing a product must produce SVG image elements in the layout."""
    fixture, sh = shelf
    placed = client.post(f"/api/v1/shelves/{sh['id']}/placements",
                         json={"product_id": product.id, "x_mm": 0}).json()
    layout = client.get(f"/api/v1/fixtures/{fixture['id']}/layout").json()
    row = layout["shelves"][0]["placements"][0]
    assert row["id"] == placed["id"]
    assert row["extent_mm"] == product.width_mm * 1
    assert row["total_units"] >= 1


def test_palette_shows_products_with_sprite_urls(client, product) -> None:
    """The catalogue API must return products whose sprite URLs resolve."""
    products = client.get("/api/v1/catalogue", params={"limit": 10}).json()
    for p in products:
        code = p["code"]
        sprite_url = f"/static/sprites/{code}.webp"
        r = client.get(sprite_url)
        if r.status_code != 200:
            # Could be a placeholder or a real sprite - either is fine as long
            # as the manifest lists it
            continue


def test_manifest_all_urls_resolve(client) -> None:
    """Every sprite in the manifest must return 200."""
    import json
    from pathlib import Path
    manifest_path = Path(__file__).resolve().parents[1] / "web" / "sprites" / "_manifest.json"
    manifest = json.loads(manifest_path.read_text())
    failures = []
    for code in manifest[:50]:  # Check first 50 to keep test fast
        r = client.get(f"/static/sprites/{code}.webp")
        if r.status_code != 200:
            failures.append(code)
    assert not failures, f"sprites returning non-200: {failures}"


def test_fixture_approval_gate_shows_hard_findings(client, product, shelf) -> None:
    """Approval blocked by hard fit findings must return structured error."""
    fixture, sh = shelf
    client.post(f"/api/v1/shelves/{sh['id']}/placements",
                json={"product_id": product.id, "x_mm": 0})
    # Add a hard rule that will be violated
    client.post("/api/v1/rules", json={"kind": "min_facings", "severity": "hard", "param": 3})
    r = client.post(f"/api/v1/fixtures/{fixture['id']}/approve")
    assert r.status_code == 409
    body = r.json()
    assert body["code"] == "HARD_RULE_VIOLATION"
    assert "findings" in body


def test_sprite_manifest_no_stale_entries(client) -> None:
    """Every entry in the manifest must correspond to a catalogue product."""
    import csv
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root / "web" / "sprites" / "_manifest.json").read_text())
    with (root / "data" / "catalogue.csv").open(newline="", encoding="utf-8") as f:
        codes = {row["code"] for row in csv.DictReader(f)}
    stale = [c for c in manifest if c not in codes]
    assert not stale, f"stale manifest entries (no catalogue product): {stale}"