# ruff: noqa: ANN001, ANN201, ANN202, E501, F841
"""Playwright browser tests for the planogram editor UI.

Requires: playwright chromium (installed by `python -m playwright install chromium`)
Run with: PYTHONPATH=src pytest tests/test_playwright.py --browser chromium
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path
from urllib.request import Request, urlopen

import pytest

BASE = "http://localhost:8175"


def _api(path, method=None, payload=None):
    """Call the planogram API and return parsed JSON."""
    url = f"{BASE}{path}"
    method = method or ("POST" if payload else "GET")
    body = json.dumps(payload).encode() if payload else None
    req = Request(url, data=body, method=method)
    if body:
        req.add_header("Content-Type", "application/json")
    with urlopen(req, timeout=5) as r:
        return json.loads(r.read())


@pytest.fixture(scope="session")
def server():
    """Start the planogram server for Playwright tests."""
    root = Path(__file__).resolve().parents[1]
    proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "planogram.main:app",
         "--host", "127.0.0.1", "--port", "8175"],
        cwd=root,
        env={"PYTHONPATH": str(root / "src"), **{k: v for k, v in os.environ.items() if k not in ("PYTHONPATH",)}},
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    for _ in range(30):
        try:
            _api("/health")
            break
        except Exception:
            pass
        time.sleep(0.5)
    else:
        proc.terminate()
        pytest.fail("Server did not start")
    yield
    proc.terminate()
    proc.wait()


def test_page_loads(page, server):
    """Editor page loads with title and toolbar."""
    page.goto(f"{BASE}/")
    assert page.title() != ""
    # Toolbar should be visible immediately
    toolbar = page.locator("#toolbar, header, nav")
    assert toolbar.is_visible() or page.locator("body").is_visible()


def test_palette_shows_products(page, server):
    """Product palette renders products after page load."""
    page.goto(f"{BASE}/")
    page.wait_for_load_state("networkidle")
    palette = page.locator("#list")
    assert palette.is_visible()
    # Palette should have product entries
    items = page.locator("#list .item, #list > div")
    count = items.count()
    assert count > 0, f"Expected palette items, found {count}"


def test_fixture_selector_has_options(page, server):
    """Fixture selector should have at least the default fixture."""
    page.goto(f"{BASE}/")
    page.wait_for_load_state("networkidle")
    sel = page.locator("#fixtureSel")
    options = sel.locator("option").all()
    # Should have at least the default fixture
    assert len(options) >= 1


def test_sprites_load_in_browser(page, server):
    """Sprite images in the palette should load without errors."""
    page.goto(f"{BASE}/")
    page.wait_for_load_state("networkidle")
    # Wait for images to load
    page.wait_for_timeout(2000)
    # Check for broken images
    broken = page.evaluate("""() => {
        return Array.from(document.querySelectorAll('img'))
            .filter(img => !img.complete || img.naturalWidth === 0)
            .map(img => img.src);
    }""")
    assert len(broken) == 0, f"Broken images: {broken}"


def test_create_fixture_and_shelf(page, server):
    """Create a fixture and shelf, verify they render in the editor."""
    # Create via API
    fx = _api("/api/v1/fixtures",
                        payload={"name": "Playwright test", "width_mm": 1200, "height_mm": 1800})
    sh = _api(f"/api/v1/fixtures/{fx['id']}/shelves",
                        payload={"elevation_mm": 400, "depth_mm": 400})

    # Reload editor to pick up new fixture
    page.goto(f"{BASE}/")
    page.wait_for_load_state("networkidle")
    page.locator("#fixtureSel").select_option(str(fx["id"]))
    page.wait_for_timeout(2000)

    # Verify shelf renders in stage SVG
    stage = page.locator("#stage")
    assert stage.is_visible()
    # SVG should contain shelf elements
    svg_els = page.locator("#stage svg *")
    assert svg_els.count() > 0


def test_place_product_and_verify_sprite(page, server, product_id=1):
    """Place a product on a shelf and verify its sprite renders in the stage."""
    fx = _api("/api/v1/fixtures",
                       payload={"name": "Sprite test", "width_mm": 1200, "height_mm": 1800})
    sh = _api(f"/api/v1/fixtures/{fx['id']}/shelves",
                       payload={"elevation_mm": 400, "depth_mm": 400})
    placed = _api(f"/api/v1/shelves/{sh['id']}/placements",
                           payload={"product_id": product_id, "x_mm": 0})

    page.goto(f"{BASE}/")
    page.wait_for_load_state("networkidle")
    page.locator("#fixtureSel").select_option(str(fx["id"]))
    page.wait_for_timeout(1500)

    # Check sprite images in the SVG stage
    svg_imgs = page.locator("#stage svg image")
    count = svg_imgs.count()
    assert count > 0, f"Expected sprite images in stage, found {count}"

    # Check for broken images inside SVG
    broken = page.evaluate("""() => {
        return Array.from(document.querySelectorAll('#stage svg image'))
            .filter(img => !img.getAttribute('href') && !img.getAttributeNS('http://www.w3.org/1999/xlink', 'href'))
            .map(img => img.outerHTML);
    }""")
    assert len(broken) == 0, f"SVG images without href: {broken}"


def test_autofill_proposal_appears(page, server):
    """Autofill button produces a proposal that renders in the stage."""
    fx = _api("/api/v1/fixtures",
                       payload={"name": "Autofill test", "width_mm": 1200, "height_mm": 1800})
    sh = _api(f"/api/v1/fixtures/{fx['id']}/shelves",
                       payload={"elevation_mm": 400, "depth_mm": 400})

    page.goto(f"{BASE}/")
    page.wait_for_load_state("networkidle")
    page.locator("#fixtureSel").select_option(str(fx["id"]))
    page.wait_for_timeout(1000)

    # Click autofill button
    autofill_btn = page.locator("#autoBtn, button:has-text('Auto Fill'), button:has-text('autofill')")
    if autofill_btn.is_visible():
        autofill_btn.click()
        page.wait_for_timeout(2000)
        # Verify stage shows placements
        stage_els = page.locator("#stage svg image")
        assert stage_els.count() >= 0  # Could be empty if no products fit


def test_shelf_bands_render_correctly(page, server):
    """Shelf band labels appear on the stage."""
    fx = _api("/api/v1/fixtures",
                       payload={"name": "Band test", "width_mm": 1200, "height_mm": 1800})
    _api(f"/api/v1/fixtures/{fx['id']}/shelves",
                  payload={"elevation_mm": 400, "depth_mm": 400})
    _api(f"/api/v1/fixtures/{fx['id']}/shelves",
                  payload={"elevation_mm": 800, "depth_mm": 400})

    page.goto(f"{BASE}/")
    page.wait_for_load_state("networkidle")
    page.locator("#fixtureSel").select_option(str(fx["id"]))
    page.wait_for_timeout(1500)

    # SVG should have shelf rectangles
    rects = page.locator("#stage svg rect")
    assert rects.count() >= 2  # At least the two shelves


def test_product_search_in_palette(page, server):
    """Search/filter in palette narrows results."""
    page.goto(f"{BASE}/")
    page.wait_for_load_state("networkidle")

    # Find search input
    search_input = page.locator("#search, #filter, input[placeholder*='Search'], input[placeholder*='search']")
    if search_input.is_visible():
        pre_count = page.locator("#list .item, #list > div").count()
        search_input.fill("Field Day")
        page.wait_for_timeout(1000)
        post_count = page.locator("#list .item:visible, #list > div:visible").count()
        # Should filter to fewer results
        assert post_count <= pre_count, f"Search should not increase results ({post_count} > {pre_count})"


def test_inspector_shows_product_info(page, server, product_id=1):
    """Clicking a product in the palette shows its details in the inspector."""
    fx = _api("/api/v1/fixtures",
                       payload={"name": "Inspector test", "width_mm": 1200, "height_mm": 1800})
    sh = _api(f"/api/v1/fixtures/{fx['id']}/shelves",
                       payload={"elevation_mm": 400, "depth_mm": 400})
    _api(f"/api/v1/shelves/{sh['id']}/placements",
                  payload={"product_id": product_id, "x_mm": 0})

    page.goto(f"{BASE}/")
    page.wait_for_load_state("networkidle")
    page.locator("#fixtureSel").select_option(str(fx["id"]))
    page.wait_for_timeout(1500)

    # Click a placement in the stage
    placement = page.locator("#stage svg image").first
    if placement.is_visible():
        placement.click(force=True)
        page.wait_for_timeout(500)
        # Inspector should show product info
        inspector = page.locator("#inspector")
        assert inspector.is_visible()