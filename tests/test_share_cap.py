# ruff: noqa: ANN001, ANN002, ANN003, ANN201, E501, E701, E702
"""B1: existing placements count toward brand_share_cap."""
from planogram.autofill import Candidate, propose
from planogram.rules import Rule

LIMITS = dict(shelf_width_mm=1200, shelf_depth_mm=450, band_mm=300,
              load_headroom_g=20_000, existing=[])


def cand(i, brand, vel=30.0):
    return Candidate(i, brand, 75, 110, 75, 430, vel, 0.2)


def test_existing_brand_width_counts_toward_cap():
    out = propose(candidates=[cand(1, "A"), cand(2, "B")],
                  rules=[Rule("brand_share_cap", "soft", 40)],
                  brand_widths={"A": 700}, **LIMITS)
    caps = [r for r in out.rejected if "cap" in r.reason]
    assert [r.product_id for r in caps] == [1]
    assert [i.product_id for i in out.items] == [2]


def test_no_existing_width_keeps_old_behaviour():
    out = propose(candidates=[cand(1, "A"), cand(2, "B")],
                  rules=[Rule("brand_share_cap", "soft", 40)],
                  brand_widths=None, **LIMITS)
    assert [i.product_id for i in out.items] == [1, 2]
