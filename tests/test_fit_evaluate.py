# ruff: noqa: ANN001, ANN003, ANN201
"""Unit tests for evaluate_fit: fixture_width, shelf_depth, band, overlap."""

from planogram.rules import FitView, evaluate_fit


def view(**kw) -> FitView:
    base = dict(id=1, x_mm=0, extent_mm=150, depth_used_mm=40, height_mm=110, stack=1)
    return FitView(**{**base, **kw})


def test_placement_extends_past_fixture() -> None:
    found = evaluate_fit(
        fixture_width_mm=1200, shelf_depth_mm=400, band_mm=1400,
        placements=[view(x_mm=1150, extent_mm=100)],
    )
    assert any(f.rule_type == "fixture_width" for f in found)
    assert found[0].severity == "hard"


def test_placement_too_deep_for_shelf() -> None:
    found = evaluate_fit(
        fixture_width_mm=1200, shelf_depth_mm=400, band_mm=1400,
        placements=[view(depth_used_mm=500)],
    )
    assert any(f.rule_type == "shelf_depth" for f in found)


def test_placement_too_tall_for_band() -> None:
    found = evaluate_fit(
        fixture_width_mm=1200, shelf_depth_mm=400, band_mm=300,
        placements=[view(height_mm=200, stack=2)],
    )
    assert any(f.rule_type == "shelf_height" for f in found)


def test_overlap_detected() -> None:
    found = evaluate_fit(
        fixture_width_mm=1200, shelf_depth_mm=400, band_mm=1400,
        placements=[
            view(id=1, x_mm=0, extent_mm=200),
            view(id=2, x_mm=100, extent_mm=150),
        ],
    )
    assert any(f.rule_type == "placement_overlap" for f in found)


def test_all_clear_passes() -> None:
    found = evaluate_fit(
        fixture_width_mm=1200, shelf_depth_mm=400, band_mm=1400,
        placements=[
            view(id=1, x_mm=0, extent_mm=150),
            view(id=2, x_mm=200, extent_mm=200),
        ],
    )
    assert found == []


# ── Edge cases ──

def test_empty_placements_returns_no_findings() -> None:
    assert evaluate_fit(
        fixture_width_mm=1200, shelf_depth_mm=400, band_mm=600, placements=[]
    ) == []


def test_negative_x_reported() -> None:
    r = evaluate_fit(
        fixture_width_mm=1200, shelf_depth_mm=400, band_mm=600,
        placements=[view(id=3, x_mm=-10, extent_mm=100)],
    )
    assert any(f.rule_type == "fixture_width" for f in r)


def test_zero_extent_no_error() -> None:
    r = evaluate_fit(
        fixture_width_mm=1200, shelf_depth_mm=400, band_mm=600,
        placements=[view(id=4, x_mm=0, extent_mm=0)],
    )
    assert len(r) == 0


def test_exact_left_edge() -> None:
    r = evaluate_fit(
        fixture_width_mm=1200, shelf_depth_mm=400, band_mm=600,
        placements=[view(id=5, x_mm=0, extent_mm=100)],
    )
    assert len(r) == 0


def test_exact_right_edge() -> None:
    r = evaluate_fit(
        fixture_width_mm=1200, shelf_depth_mm=400, band_mm=600,
        placements=[view(id=6, x_mm=1100, extent_mm=100)],
    )
    assert len(r) == 0


def test_beyond_right_edge_reported() -> None:
    r = evaluate_fit(
        fixture_width_mm=1200, shelf_depth_mm=400, band_mm=600,
        placements=[view(id=7, x_mm=1100, extent_mm=110)],
    )
    assert any(f.rule_type == "fixture_width" for f in r)


def test_depth_exact_fit() -> None:
    r = evaluate_fit(
        fixture_width_mm=1200, shelf_depth_mm=400, band_mm=600,
        placements=[view(id=8, x_mm=0, extent_mm=100, depth_used_mm=400)],
    )
    assert not any(f.rule_type == "shelf_depth" for f in r)


def test_depth_over() -> None:
    r = evaluate_fit(
        fixture_width_mm=1200, shelf_depth_mm=400, band_mm=600,
        placements=[view(id=9, x_mm=0, extent_mm=100, depth_used_mm=450)],
    )
    assert any(f.rule_type == "shelf_depth" for f in r)


def test_band_exact_fit() -> None:
    r = evaluate_fit(
        fixture_width_mm=1200, shelf_depth_mm=400, band_mm=600,
        placements=[view(id=10, x_mm=0, extent_mm=100, height_mm=600, stack=1)],
    )
    assert not any(f.rule_type == "shelf_height" for f in r)


def test_band_over() -> None:
    r = evaluate_fit(
        fixture_width_mm=1200, shelf_depth_mm=400, band_mm=600,
        placements=[view(id=11, x_mm=0, extent_mm=100, height_mm=600, stack=2)],
    )
    assert any(f.rule_type == "shelf_height" for f in r)


def test_touching_no_overlap() -> None:
    r = evaluate_fit(
        fixture_width_mm=1200, shelf_depth_mm=400, band_mm=600,
        placements=[
            view(id=12, x_mm=0, extent_mm=100),
            view(id=13, x_mm=100, extent_mm=100),
        ],
    )
    assert not any(f.rule_type == "placement_overlap" for f in r)


def test_multiple_findings() -> None:
    r = evaluate_fit(
        fixture_width_mm=1200, shelf_depth_mm=400, band_mm=600,
        placements=[view(id=14, x_mm=-50, extent_mm=200, depth_used_mm=500)],
    )
    codes = {f.rule_type for f in r}
    assert "fixture_width" in codes
    assert "shelf_depth" in codes