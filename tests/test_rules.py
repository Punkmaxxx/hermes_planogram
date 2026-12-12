# ruff: noqa: ANN001, ANN002, ANN003, ANN201, E501, E701, E702
from planogram.rules import PlacementView, Rule, evaluate, has_hard

CTX = dict(shelf_elevation_mm=800, shelf_width_mm=1200, shelf_load_g=20_000, current_load_g=1000)


def view(**kw):
    base = dict(id=1, brand="Field Day", velocity=10.0, facings=2, stack=1, x_mm=0, extent_mm=150)
    return PlacementView(**{**base, **kw})


def test_max_facings_is_hard():
    found = evaluate(placements=[view(facings=8)], rules=[Rule("max_facings", "hard", 6)], **CTX)
    assert has_hard(found)


def test_disabled_rule_ignored():
    assert evaluate(placements=[view(facings=8)], rules=[Rule("max_facings", "hard", 6, False)], **CTX) == []


def test_eye_level_flags_fast_mover_low():
    found = evaluate(placements=[view(velocity=40)], rules=[Rule("eye_level", "soft", 20)],
                     **{**CTX, "shelf_elevation_mm": 120})
    assert found[0].rule_type == "eye_level"


def test_brand_block_split():
    placements = [view(id=1, brand="A", x_mm=0), view(id=2, brand="B", x_mm=200),
                  view(id=3, brand="A", x_mm=400)]
    found = evaluate(placements=placements, rules=[Rule("brand_block", "soft")], **CTX)
    assert any(f.rule_type == "brand_block" for f in found)


def test_share_cap():
    found = evaluate(placements=[view(extent_mm=900)], rules=[Rule("brand_share_cap", "soft", 50)], **CTX)
    assert found[0].rule_type == "brand_share_cap"


def test_overload_is_hard():
    assert has_hard(evaluate(placements=[], rules=[], **{**CTX, "current_load_g": 25_000}))
