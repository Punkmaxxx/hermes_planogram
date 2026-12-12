# ruff: noqa: ANN001, ANN002, ANN003, ANN201, E501, E701, E702
from hypothesis import given
from hypothesis import strategies as st

from planogram.units import depth_used, extent, in_eye_band, total_units, units_deep


def test_side_swaps_axes():
    assert extent("front", 80, 200) == 80
    assert extent("side", 80, 200) == 200
    assert depth_used("front", 80, 200) == 200
    assert depth_used("side", 80, 200) == 80


def test_units_deep_floors():
    assert units_deep(400, 75) == 5
    assert units_deep(70, 75) == 0


def test_eye_band():
    assert in_eye_band(1200)
    assert not in_eye_band(120)


@given(depth=st.integers(80, 900), product=st.integers(1, 300),
       f=st.integers(1, 6), s=st.integers(1, 3))
def test_more_depth_never_lowers_capacity(depth, product, f, s):
    base = units_deep(depth, product)
    assert units_deep(depth + 50, product) >= base
    assert total_units(f, base, s) == f * base * s


def test_side_swaps_width_and_depth():
    assert extent("side", 80, 40) == 40
    assert depth_used("side", 80, 40) == 80


def test_top_stack_keeps_the_front_footprint():
    assert extent("top_stack", 80, 40) == extent("front", 80, 40)
    assert depth_used("top_stack", 80, 40) == 0
    assert units_deep(450, 0, "top_stack") == 1
