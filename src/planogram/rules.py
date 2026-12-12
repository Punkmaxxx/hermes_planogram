"""Rule table and evaluator. Rules are data; evaluation is pure."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

from .units import in_eye_band, inch, mass

Severity = Literal["hard", "soft"]
RuleType = Literal[
    "max_facings", "min_facings", "stack_limit",
    "brand_share_cap", "category_share_cap", "eye_level", "brand_block",
]

RULE_TYPES: tuple[RuleType, ...] = (
    "max_facings", "min_facings", "stack_limit",
    "brand_share_cap", "category_share_cap", "eye_level", "brand_block",
)

DEFAULTS: dict[RuleType, int] = {
    "max_facings": 6, "min_facings": 1, "stack_limit": 2,
    "brand_share_cap": 60, "category_share_cap": 45,
    "eye_level": 20, "brand_block": 0,
}

HINTS: dict[RuleType, str] = {
    "max_facings": "cap facings per SKU",
    "min_facings": "floor facings per SKU",
    "stack_limit": "units stacked vertically",
    "brand_share_cap": "% of shelf linear",
    "category_share_cap": "% of shelf linear per category",
    "eye_level": "velocity/wk that must sit at eye level",
    "brand_block": "one contiguous run per brand",
}

DEFAULT_SEVERITY: dict[RuleType, Severity] = {
    "max_facings": "hard", "min_facings": "hard", "stack_limit": "hard",
    "brand_share_cap": "soft", "category_share_cap": "soft",
    "eye_level": "soft", "brand_block": "soft",
}


@dataclass(frozen=True, slots=True)
class Rule:
    type: RuleType
    severity: Severity = "soft"
    param: int = 0
    enabled: bool = True


@dataclass(frozen=True, slots=True)
class Finding:
    rule_type: str
    severity: Severity
    message: str
    placement_ids: tuple[int, ...] = field(default_factory=tuple)


@dataclass(frozen=True, slots=True)
class PlacementView:
    id: int
    brand: str
    velocity: float
    facings: int
    stack: int
    x_mm: int
    extent_mm: int
    category: str = ""


@dataclass(frozen=True, slots=True)
class FitView:
    id: int
    x_mm: int
    extent_mm: int
    depth_used_mm: int
    height_mm: int
    stack: int


def _on(rules: list[Rule], t: RuleType) -> Rule | None:
    return next((r for r in rules if r.enabled and r.type == t), None)


def evaluate_fit(
    *,
    fixture_width_mm: int,
    shelf_depth_mm: int,
    band_mm: int,
    placements: list[FitView],
) -> list[Finding]:
    """Find placements invalidated by changed dimensions or a changed fixture."""
    out: list[Finding] = []
    furthest: FitView | None = None
    for placement in sorted(placements, key=lambda p: p.x_mm):
        end = placement.x_mm + placement.extent_mm
        if placement.x_mm < 0 or end > fixture_width_mm:
            out.append(Finding(
                "fixture_width", "hard",
                f"placement {placement.id} extends outside {fixture_width_mm}mm fixture",
                (placement.id,),
            ))
        if placement.depth_used_mm > shelf_depth_mm:
            out.append(Finding(
                "shelf_depth", "hard",
                f"placement {placement.id} uses {placement.depth_used_mm}mm depth "
                f"on a {shelf_depth_mm}mm shelf",
                (placement.id,),
            ))
        if placement.height_mm * placement.stack > band_mm:
            out.append(Finding(
                "shelf_height", "hard",
                f"placement {placement.id} needs {placement.height_mm * placement.stack}mm "
                f"height in a {band_mm}mm band",
                (placement.id,),
            ))
        if furthest is not None and placement.x_mm < furthest.x_mm + furthest.extent_mm:
            out.append(Finding(
                "placement_overlap", "hard",
                f"placements {furthest.id} and {placement.id} overlap",
                (furthest.id, placement.id),
            ))
        if furthest is None or end > furthest.x_mm + furthest.extent_mm:
            furthest = placement
    return out


def evaluate(
    *,
    shelf_elevation_mm: int,
    shelf_width_mm: int,
    shelf_load_g: int,
    current_load_g: int,
    placements: list[PlacementView],
    rules: list[Rule],
) -> list[Finding]:
    out: list[Finding] = []

    if current_load_g > shelf_load_g:
        out.append(
            Finding(
                "shelf_overload",
                "hard",
                f"shelf at {inch(shelf_elevation_mm)} overloaded: "
                f"{mass(current_load_g)} over {mass(shelf_load_g)} rating",
            )
        )

    for p in placements:
        if (r := _on(rules, "max_facings")) and p.facings > r.param:
            out.append(
                Finding("max_facings", r.severity,
                        f"{p.brand} at {p.facings} facings, cap {r.param}", (p.id,))
            )
        if (r := _on(rules, "min_facings")) and p.facings < r.param:
            out.append(
                Finding("min_facings", r.severity,
                        f"{p.brand} at {p.facings} facings, floor {r.param}", (p.id,))
            )
        if (r := _on(rules, "stack_limit")) and p.stack > r.param:
            out.append(
                Finding("stack_limit", r.severity,
                        f"{p.brand} stacked {p.stack}, cap {r.param}", (p.id,))
            )
        if (r := _on(rules, "eye_level")) and p.velocity >= r.param:
            if not in_eye_band(shelf_elevation_mm):
                out.append(
                    Finding("eye_level", r.severity,
                            f"{p.brand} ({p.velocity}/wk) at {inch(shelf_elevation_mm)}", (p.id,))
                )

    if (r := _on(rules, "brand_block")) and len(placements) > 1:
        runs: dict[str, int] = {}
        last: str | None = None
        for p in sorted(placements, key=lambda q: q.x_mm):
            if p.brand != last:
                runs[p.brand] = runs.get(p.brand, 0) + 1
            last = p.brand
        for brand, count in runs.items():
            if count > 1:
                out.append(Finding("brand_block", r.severity, f"{brand} appears in {count} runs"))

    if (r := _on(rules, "brand_share_cap")) and placements and shelf_width_mm:
        used: dict[str, int] = {}
        for p in placements:
            used[p.brand] = used.get(p.brand, 0) + p.extent_mm
        for brand, mm in used.items():
            pct = mm / shelf_width_mm * 100
            if pct > r.param:
                out.append(
                    Finding("brand_share_cap", r.severity,
                            f"{brand} at {pct:.0f}% of shelf, cap {r.param}%")
                )

    if (r := _on(rules, "category_share_cap")) and placements and shelf_width_mm:
        used_cat: dict[str, int] = {}
        for p in placements:
            used_cat[p.category] = used_cat.get(p.category, 0) + p.extent_mm
        for cat, mm in used_cat.items():
            pct = mm / shelf_width_mm * 100
            if pct > r.param:
                out.append(
                    Finding("category_share_cap", r.severity,
                            f"{cat} at {pct:.0f}% of shelf, cap {r.param}%")
                )

    return out


def has_hard(findings: list[Finding]) -> bool:
    return any(f.severity == "hard" for f in findings)


def default_rules() -> list[Rule]:
    return [
        Rule(t, DEFAULT_SEVERITY[t], DEFAULTS[t], True) for t in RULE_TYPES
    ]
