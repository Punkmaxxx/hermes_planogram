# ruff: noqa: ANN001, ANN002, ANN003, ANN201, E501, E701, E702
"""A1: top_stack is one deep; front/side arithmetic unchanged."""
from planogram.units import depth_used, total_units, units_deep


def test_top_stack_depth_used_is_zero() -> None:
    assert depth_used("top_stack", 80, 40) == 0


def test_top_stack_is_one_deep() -> None:
    assert units_deep(450, 0, "top_stack") == 1
    assert units_deep(80, 0, "top_stack") == 1


def test_top_stack_total_units_no_double_count() -> None:
    assert total_units(3, 1, 2) == 6


def test_front_and_side_unchanged() -> None:
    assert depth_used("front", 80, 40) == 40
    assert depth_used("side", 80, 40) == 80
    assert units_deep(450, 40) == 11
    assert units_deep(450, 40, "front") == 11
    assert units_deep(80, 40, "front") == 2
    assert units_deep(40, 40, "front") == 1
    assert units_deep(39, 40, "front") == 0
