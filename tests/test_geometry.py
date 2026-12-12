# ruff: noqa: ANN001, ANN002, ANN003, ANN201, E501, E701, E702
import pytest
from hypothesis import given
from hypothesis import strategies as st

from planogram.geometry import Span, is_clear, nearest_slot, packed_left


def test_span_rejects_inverted():
    with pytest.raises(ValueError):
        Span(10, 5)


def test_clear_respects_bounds_and_overlap():
    assert is_clear(1000, [], 0, 100)
    assert not is_clear(1000, [], 950, 100)
    assert not is_clear(1000, [Span(0, 100)], 50, 60)


def test_nearest_slot_finds_gap():
    assert nearest_slot(1000, [Span(0, 100), Span(200, 300)], 150, 100) == 100


def test_nearest_slot_none_when_full():
    assert nearest_slot(100, [Span(0, 100)], 0, 10) is None


def test_packed_left():
    assert packed_left([Span(0, 50), Span(60, 90)]) == 90


@given(spans=st.lists(st.tuples(st.integers(0, 900), st.integers(1, 100)), max_size=8),
       x=st.integers(0, 1000), w=st.integers(1, 100))
def test_never_returns_overlapping_slot(spans, x, w):
    occupied, cursor = [], 0
    for start, width in spans:
        occupied.append(Span(cursor + start, cursor + start + width))
        cursor += start + width
    found = nearest_slot(cursor + 100, occupied, x, w)
    if found is not None:
        probe = Span(found, found + w)
        assert not any(probe.overlaps(s) for s in occupied)
