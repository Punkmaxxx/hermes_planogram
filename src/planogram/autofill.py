"""Proposal-only auto-fill. Ranks candidates and lays them left to right; never mutates a layout."""

from __future__ import annotations

import random
from dataclasses import dataclass

from .geometry import Span, is_clear
from .rules import Rule
from .units import depth_used, units_deep


@dataclass(frozen=True, slots=True)
class Candidate:
    id: int
    brand: str
    width_mm: int
    height_mm: int
    depth_mm: int
    weight_g: int
    velocity: float
    margin: float
    stack_max: int = 1


@dataclass(frozen=True, slots=True)
class ProposedItem:
    product_id: int
    x_mm: int
    facings: int
    stack: int
    reason: str


@dataclass(frozen=True, slots=True)
class Rejection:
    product_id: int
    reason: str


@dataclass(frozen=True, slots=True)
class Proposal:
    items: list[ProposedItem]
    rejected: list[Rejection]


def _param(rules: list[Rule], t: str, default: int) -> int:
    for r in rules:
        if r.enabled and r.type == t:
            return r.param
    return default


def _wanted_facings(velocity: float) -> int:
    if velocity >= 25:
        return 3
    if velocity >= 15:
        return 2
    return 1


def _min_need(c: Candidate, shelf_depth_mm: int) -> int:
    """Grams for one facing, one deep, one high - the smallest useful placement."""
    used = depth_used("front", c.width_mm, c.depth_mm)
    return c.weight_g * max(1, units_deep(shelf_depth_mm, used, "front"))


def _first_fit(occupied: list[Span], shelf_width_mm: int, width: int) -> int | None:
    """Leftmost x where width fits clear of everything, or None."""
    if width > shelf_width_mm:
        return None
    x = 0
    while x + width <= shelf_width_mm:
        if is_clear(shelf_width_mm, occupied, x, width):
            return x
        x += 5
    return None


def _order(
    groups: dict[str, list[Candidate]], randomness: float, rng: random.Random
) -> list[Candidate]:
    """Brands strongest first, then each brand's own block. Jitter shuffles neighbours."""
    best = {b: max(c.velocity for c in g) for b, g in groups.items()}

    def jitter() -> float:
        return rng.uniform(-1.0, 1.0) * randomness * 5.0

    def brand_key(b: str) -> float:
        return -(best[b] + jitter())

    def cand_key(c: Candidate) -> tuple[float, float, int]:
        return (-(c.velocity + jitter()), -c.margin, -c.weight_g)

    ordered: list[Candidate] = []
    for brand in sorted(groups, key=brand_key):
        ordered += sorted(groups[brand], key=cand_key)
    return ordered


def propose(
    *,
    shelf_width_mm: int,
    shelf_depth_mm: int,
    band_mm: int,
    load_headroom_g: int,
    existing: list[Span],
    candidates: list[Candidate],
    rules: list[Rule],
    brand_widths: dict[str, int] | None = None,
    randomness: float = 0.0,
    seed: int | None = None,
) -> Proposal:
    randomness = max(0.0, min(1.0, randomness))
    rng = random.Random(seed)

    max_f = _param(rules, "max_facings", 6)
    min_f = _param(rules, "min_facings", 1)
    stack_cap = _param(rules, "stack_limit", 2)
    share_cap = _param(rules, "brand_share_cap", 100)

    groups: dict[str, list[Candidate]] = {}
    for c in candidates:
        groups.setdefault(c.brand, []).append(c)
    ordered = _order(groups, randomness, rng)

    items: list[ProposedItem] = []
    rejected: list[Rejection] = []
    occupied = list(existing)
    remaining = load_headroom_g
    # a part-full shelf counts toward the cap: seed with existing widths
    brand_used: dict[str, int] = dict(brand_widths or {})

    for idx, c in enumerate(ordered):
        if c.height_mm > band_mm:
            rejected.append(Rejection(c.id, "too tall"))
            continue
        if c.depth_mm > shelf_depth_mm:
            rejected.append(Rejection(c.id, "too deep"))
            continue

        used_pct = brand_used.get(c.brand, 0) / shelf_width_mm * 100 if shelf_width_mm else 0
        if len(groups) > 1 and used_pct >= share_cap:
            rejected.append(Rejection(c.id, f"{c.brand} at {share_cap}% cap"))
            continue

        if randomness and rng.random() < randomness * 0.15:
            rejected.append(Rejection(c.id, "skipped"))
            continue

        per_unit = _min_need(c, shelf_depth_mm)
        stack = min(stack_cap, max(1, c.stack_max),
                    max(1, band_mm // c.height_mm))

        facings = min(_wanted_facings(c.velocity), max_f)
        if randomness and rng.random() < randomness * 0.6:
            facings = min(max_f, max(min_f, facings + rng.choice((-1, 1))))

        # keep one facing's worth of load free for every viable SKU still to come,
        # so an early fast mover cannot consume the shelf and starve the rest.
        reserve = 0
        for other in ordered[idx + 1:]:
            if other.height_mm <= band_mm and other.depth_mm <= shelf_depth_mm:
                reserve += _min_need(other, shelf_depth_mm)
        # a shelf holds a fraction of the catalogue; reserving for every SKU
        # still to come drives the budget negative and nothing gets placed.
        reserve = min(reserve, int(load_headroom_g * 0.6))
        budget = remaining - reserve

        # breadth beats depth: shed stack before facings
        x: int | None = None
        for st in range(stack, 0, -1):
            for f in range(facings, min_f - 1, -1):
                spot = _first_fit(occupied, shelf_width_mm, c.width_mm * f)
                if spot is not None and per_unit * f * st <= budget:
                    x, facings, stack = spot, f, st
                    break
            if x is not None:
                break

        if x is None:
            rejected.append(Rejection(c.id, "no width or load headroom"))
            continue

        width = c.width_mm * facings
        items.append(ProposedItem(c.id, x, facings, stack,
                                  f"{c.velocity:.0f}/wk · {facings}f × {stack} high"))
        occupied.append(Span(x, x + width))
        brand_used[c.brand] = brand_used.get(c.brand, 0) + width
        remaining -= per_unit * facings * stack

    return Proposal(items, rejected)
