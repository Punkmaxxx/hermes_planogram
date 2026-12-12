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