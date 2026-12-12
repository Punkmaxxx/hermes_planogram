# ruff: noqa: ANN001, ANN002, ANN003, ANN201, E501, E701, E702
"""Stack caps: formats are data; autofill and the API edge honour them."""

from planogram.autofill import Candidate, propose
from planogram.formats import stack_caps
from planogram.rules import Rule

LIMITS = dict(shelf_width_mm=1200, shelf_depth_mm=450, band_mm=300,
              load_headroom_g=20_000, existing=[])


def test_caps_from_data():
    caps = stack_caps()
    assert caps["can12std"] == 2
    assert caps["can110"] == 1
    assert caps["jar12"] == 2
    assert caps["jar16"] == 1
    assert caps["bag16"] == 1


def cand(i, stack_max=1):
    return Candidate(i, "A", 75, 110, 75, 430, 30.0, 0.2, stack_max)


def test_autofill_respects_format_cap():
    out = propose(candidates=[cand(1, stack_max=1)], rules=[], **LIMITS)
    assert out.items[0].stack == 1


def test_autofill_allows_stackable_cans():
    out = propose(candidates=[cand(1, stack_max=2)], rules=[], **LIMITS)
    assert out.items[0].stack == 2


def test_rule_cap_still_wins():
    out = propose(candidates=[cand(1, stack_max=2)],
                  rules=[Rule("stack_limit", "soft", 1)], **LIMITS)
    assert out.items[0].stack == 1
